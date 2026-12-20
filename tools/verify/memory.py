"""Measure generated pilot modules in dependency order. Structural checks only, not legal advice."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import PINS, extract, revision
from verify.corpus import NOTICE, dump
from verify.review import python
from verify.round5 import digest

MIB = 1024 * 1024
ITA = "Dlm1512300"
GUARD, TARGET = 6144 * MIB, 4096 * MIB
DARWIN = sys.platform == "darwin"
TIME = ["/usr/bin/time", "-l" if DARWIN else "-v"]
# When macOS denies time's sysctl, it exits 1 even after successful Lean.
# Have its immediate child collect the direct Lean process's rusage.
HELPER = """
import os,subprocess,sys
proc=subprocess.Popen(sys.argv[1:])
_,status,rusage=os.wait4(proc.pid,0)
proc.returncode=os.waitstatus_to_exitcode(status)
print('lean-usage',proc.returncode,rusage.ru_maxrss,flush=True)
"""


def rss(output, darwin):
    pattern = (r"(\d+)\s+maximum resident set size" if darwin else
               r"Maximum resident set size \(kbytes\):\s*(\d+)")
    m = re.search(pattern, output)
    if not m:
        raise ValueError("No peak RSS in time output")
    return int(m[1]) * (1 if darwin else 1024)


def time_lean(folder, lean, path, fallback):
    args = [str(lean), "-M6144", "--root=.", "-o", str(path.with_suffix(".olean")), str(path)]
    command = TIME + ([sys.executable, "-IB", "-c", HELPER] if fallback else []) + args
    proc = subprocess.run(command, cwd=folder, capture_output=True, timeout=1800, text=True,
                          env={"LEAN_PATH": ".", "LC_ALL": "C"})
    if fallback:
        rc, peak = map(int, re.findall(r"lean-usage (-?\d+) (\d+)", proc.stdout)[-1])
    else:
        rc, peak = proc.returncode, rss(proc.stderr, DARWIN)
    if peak <= 0:
        raise ValueError("Invalid RSS")
    return dict(file=path.as_posix(), rc=rc, peak_rss_bytes=peak)


def signature(sources):
    # Reordering declaration blocks between files is harmless. Compare the
    # actual declarations (including theorem statements and proof bodies).
    declarations, counts = {}, {"IntRef": 0, "ExtRef": 0}
    for text in sources:
        current = None
        for line in text.splitlines():
            found = re.match(r"^(?:def|theorem|abbrev|lemma|opaque)\s+(\S+)", line)
            if found:
                current = found[1]
                if current in declarations:
                    raise ValueError("Duplicate declaration " + current)
                declarations[current] = []
            if current and line.strip() and not line.startswith(("--", "import ", "open ", "set_option ")):
                declarations[current].append(line.rstrip())
            match = re.match(r"\s*(IntRef|ExtRef)\.mk ", line)
            if match:
                counts[match[1]] += 1
    if not declarations:
        raise ValueError("No generated declarations")
    digest = hashlib.sha256(json.dumps(declarations, sort_keys=True).encode()).hexdigest()
    return dict(declarations=len(declarations), sha256=digest, references=counts)


def generate(folder, pilot):
    python(folder, "tools/ingest.py", pilot.resolve(), "--classification", "pco", "-o", "norm")
    python(folder, "tools/generate.py", "norm", "-o", ".")
    modules = {}
    for path in sorted(pilot.glob("*.xml")):
        root = ET.parse(path).getroot()
        ident = root.attrib["id"]
        module = "".join(x.capitalize() for x in re.findall("[a-zA-Z0-9]+", ident))
        modules[module] = dict(id=ident, title=" ".join("".join(root.find("cover/title").itertext()).split()))
    if len(modules) != 25 or ITA not in modules:
        raise ValueError("Need the 25 pilot Acts")
    return modules


def dependencies(folder, module):
    """Include all split check imports, in topological order, once per Act."""
    paths = {}
    def visit(name):
        if name in paths:
            if paths[name] is None:
                raise ValueError("Check import cycle")
            return
        paths[name] = None
        path = Path(*name.split(".")).with_suffix(".lean")
        source = (folder / path).read_text()
        for dep in re.findall(r"^import (Gen\.(?!Data\.)[\w.]+)", source, re.M):
            visit(dep)
        del paths[name]
        paths[name] = path
    visit("Gen.Check." + module)
    return list(paths.values())


def fingerprint(folder):
    paths = [Path("Gen/Data") / (ITA + ".lean"), *dependencies(folder, ITA)]
    return signature((folder / p).read_text() for p in paths)


def pilot_signature(folder, modules):
    """Use only reachable checks. Orphaned modules cannot mask lost declarations."""
    paths = [p for name in modules for p in dependencies(folder, name)]
    if sorted(folder / p for p in paths) != sorted((folder / "Gen/Check").rglob("*.lean")):
        raise ValueError("Unreachable or shared check module")
    sources = [(folder / p).read_text() for p in paths]
    claims = signature(sources)
    statements = {line for text in sources for line in text.splitlines() if line.startswith("theorem ")}
    claims.update(data_sha256=digest(folder / "Gen/Data", "*.lean"),
                  theorems=len(statements),
                  decide_kernel=sum(line.strip() == "decide +kernel" for src in sources for line in src.splitlines()))
    return claims, statements


def coverage(folder, baseline, earlier, modules):
    actual, statements = pilot_signature(folder, modules)
    control, original = pilot_signature(baseline, modules)
    old, prior = pilot_signature(earlier, modules)
    if actual != control or statements != original:
        raise ValueError("Split changed pilot declarations or data")
    if (actual["data_sha256"] != old["data_sha256"] or not prior < original or len(prior) != 384 or
            actual["references"] != {"IntRef": 29645, "ExtRef": 2085} or
            actual["theorems"] != 386 or actual["decide_kernel"] != 336):
        raise ValueError("Unsplit coverage control changed")
    return dict(**actual, previous=old, added_theorems=sorted(line.split()[1] for line in original - prior))


def passed(acts, split):
    return all(row["rc"] == 0 and 0 < row["peak_rss_bytes"] <= (TARGET if split else GUARD)
               for row in acts.values())


def measure(rev, pilot, archives, ref, split):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        revisions = [rev, ref]
        full = list(PINS).index(rev) >= list(PINS).index(revision("fdaadd5"))
        if full:
            revisions.extend([revision("1edf99b"), revision("c88297e")])
        trees = extract(ROOT, dest, list(dict.fromkeys(revisions)), archives)
        folder, baseline = dest / rev[:7], dest / ref[:7]
        acts = generate(folder, pilot)
        for other in trees:
            if other != rev and generate(dest / other[:7], pilot) != acts:
                raise ValueError("Pilot changed between revisions")
        details = {"platform": sys.platform}
        if full:
            details["pilot"] = coverage(folder, dest / "1edf99b", dest / "c88297e", acts)
        actual, control = fingerprint(folder), fingerprint(baseline)
        if len(dependencies(baseline, ITA)) != 1 or actual != control:
            raise ValueError(f"ITA comparison failed {actual} vs {control}")
        split_count = len(dependencies(folder, ITA))
        if split and split_count == 1:
            raise ValueError("Declared split has no imported check shards")
        split = split or split_count > 1
        toolchain = (folder / "lean-toolchain").read_text().strip().replace("/", "--").replace(":", "---")
        lean = Path.home() / ".elan/toolchains" / toolchain / "bin/lean"
        probe = subprocess.run(TIME + ["/usr/bin/true"], capture_output=True, text=True)
        fallback = DARWIN and "sysctl" in probe.stderr and probe.returncode != 0
        if not fallback:
            rss(probe.stderr, DARWIN)

        def run(path):
            return time_lean(folder, lean, path, fallback)
        basic = run(Path("NzLaw/Basic.lean"))
        if basic["rc"]:
            raise ValueError("Could not compile NzLaw.Basic")
        for module, row in acts.items():
            row["data"] = run(Path("Gen/Data") / (module + ".lean"))
        for module, row in acts.items():
            row["checks"] = [run(p) for p in dependencies(folder, module)]
            parts = [row["data"], *row["checks"]]
            row["peak_rss_bytes"] = max(p["peak_rss_bytes"] for p in parts)
            row["rc"] = next((p["rc"] for p in parts if p["rc"]), 0)
            print(module, row["rc"], round(row["peak_rss_bytes"]/MIB), "MiB", flush=True)
        return dict(trees=trees, revision=rev, **details, unsplit=ref, split_done=split, ita_check_modules=split_count,
                    ita_equivalent=True, ita=actual, guard_bytes=GUARD, target_bytes=TARGET,
                    measurement="time -l with wait4 (sysctl denied)" if fallback else " ".join(TIME),
                    basic=basic, acts=acts, successful=sum(r["rc"] == 0 for r in acts.values()),
                    over_target=[m for m, r in acts.items() if r["peak_rss_bytes"] > TARGET])


def series_path(folder, rev, platform):
    # Keep the original macOS filenames so earlier links remain valid.
    suffix = "" if platform == "darwin" else "-" + platform
    return folder / f"memory-{rev[:7]}{suffix}.json"


def structure(report):
    """Stable build evidence shared by full reports and audit extracts."""
    data = {k: report[k] for k in ("revision", "trees", "unsplit", "split_done", "ita_check_modules",
                                  "ita_equivalent", "ita")}
    if "pilot" in report:
        data["pilot"] = report["pilot"]
    if "acts" in report:
        data["modules"] = {m: [a["data"]["file"], *(p["file"] for p in a["checks"])]
                           for m, a in report["acts"].items()}
    else:
        data["modules"] = report["modules"]
    return data


def check_report(actual, saved):
    if structure(actual) != structure(saved):
        raise ValueError("Changed modules, revisions or declaration evidence")
    if not actual["ita_equivalent"] or not passed(actual["acts"], actual["split_done"]):
        raise ValueError("Build failed or exceeded the active limit")
    # RSS fluctuates even on one host. Check the local outcome, never exact bytes.
    if actual["platform"] == saved["platform"]:
        if bool(actual["over_target"]) != bool(saved["over_target"]):
            raise ValueError("Local 4 GiB outcome changed")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision", type=revision)
    ap.add_argument("pilot", type=Path)
    ap.add_argument("--unsplit", type=revision, help="pinned control from the same generation of claims")
    ap.add_argument("--archives", type=Path)
    ap.add_argument("--split-done", action="store_true", help="require a split and enforce 4 GiB")
    ap.add_argument("--check", action="store_true", help="verify a fresh build without writing measurements")
    ap.add_argument("--reference", type=Path, help="compare with this saved series, including another platform")
    args = ap.parse_args()
    if args.reference and not args.check:
        ap.error("--reference requires --check")
    earlier = list(PINS).index(args.revision) < list(PINS).index(revision("1177a5c"))
    later = list(PINS).index(args.revision) >= list(PINS).index(revision("fdaadd5"))
    ref = args.unsplit or revision("c88297e" if earlier else "1edf99b" if later else "1177a5c")
    report = measure(args.revision, args.pilot, args.archives, ref, args.split_done)
    target = series_path(ROOT / "results/astra", args.revision, sys.platform)
    if args.check:
        reference = args.reference or (target if target.exists() else
                                       series_path(target.parent, args.revision, "darwin"))
        check_report(report, json.loads(reference.read_bytes()))
    else:
        dump(target, report)
    print(NOTICE, report["successful"], "successful,", len(report["over_target"]), "over target")
    if not passed(report["acts"], report["split_done"]):
        raise SystemExit("Lean failed or exceeded the active guard")


if __name__ == "__main__":
    main()
