#!/usr/bin/env python3
"""Replay Astra's offline --check commands in an export or checkout."""
import argparse
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Direct script execution must not shadow the standard library queue module.
if __name__ == "__main__":
    sys.path.pop(0)
sys.path.insert(0, str(ROOT / "tools"))
from concurrent.futures import ThreadPoolExecutor
from verify import queue, review, round5, round6
from verify.archives import PINS, extract, revision, supplied_tree, tree_hash

# Each group runs in order, sharing only its own temporary inputs.
GROUPS = (
    ("scale",), ("round6",), ("extract_adapter", "extract_review"),
    ("extract", "extract_control", "extract_compare", "b12"), ("queue",), ("failclosed",),
    ("review",), ("amendments",), ("timeline",), ("alignment",), ("round5",),
    ("evidence",), ("repealed",), ("reuse",), ("memory",),
)
NEEDS = {
    "amendments": ("3a6ed75",), "timeline": ("79fb26a",), "alignment": ("fcf050a",),
    "round6": ("c88297e", *round6.REVS), "round5": round5.REVS, "queue": queue.REVS,
    "review": (review.BASE[:7], *review.STEPS), "failclosed": ("79fb26a", "1edf99b"),
    "memory": ("79fb26a", "1edf99b", "c88297e"), "extract_adapter": ("82bed04",),
    "extract_review": ("82bed04", "41a4de9", "1b280c2"), "extract_compare": ("6094348",),
    "b12": ("d8a75be",),
}


def availability(root, archives, rev):
    """Only absence permits a skip. Corrupt or incomplete supplied trees fail."""
    if archives is not None:
        src = supplied_tree(archives, rev)
        if not src.exists() and not src.is_symlink():
            return "missing"
        try:
            if src.is_symlink() or not src.is_dir() or tree_hash(src).hex() != PINS[rev]:
                return "invalid"
            if src.name != rev and src.with_suffix(".tree").read_text().strip() != PINS[rev]:
                return "invalid"
        except (OSError, ValueError):
            return "invalid"
    else:
        if not (root / ".git").exists() or not shutil.which("git"):
            return "missing"
        probe = subprocess.run(["git", "log", "-1", "--format=%H", rev], cwd=root, capture_output=True)
        if probe.returncode or probe.stdout.strip() != rev.encode():
            return "missing"
    return "available"


def run(cwd, script, *args, expected=0):
    proc = subprocess.run([sys.executable, "-B", script, *args], cwd=cwd, capture_output=True)
    if proc.returncode != expected:
        raise RuntimeError(f"{Path(script).name} exited {proc.returncode}, expected {expected}")


def check(name, tmp, corpus, pilot, archives):
    def verify(*args):
        run(ROOT, f"tools/verify/{name}.py", *args, "--check")

    def tree(*keys):
        extract(ROOT, tmp, [revision(k) for k in keys], archives)
        return tmp / keys[0]

    def ingest(source, norm, expected):
        run(source, "tools/ingest.py", corpus / "xml", "--recursive", "--classification", "pco",
            "--quiet", "-o", norm, expected=expected)

    astra = tmp / "astra.jsonl"
    norm, adapter = tmp / "norm", tmp / "adapter"
    if name == "extract":
        verify(corpus, "--jsonl", astra)
    elif name == "extract_control":
        verify(astra)
    elif name == "extract_compare":
        source = tree("6094348")
        ingest(source, norm, 0)
        other = tmp / "claude"
        run(source, "tools/extract.py", norm, "--manifest", corpus / "manifest.jsonl", "-o", other)
        run(source, "tools/extract_check.py", other, "--expect", "results/extract/manifest.json")
        verify(other, astra)
    elif name == "b12":
        args = [corpus, "--pilot-xml", pilot, "--astra", astra]
        if archives is not None:
            args.extend(["--archives", archives])
        verify(*args)
    elif name == "extract_adapter":
        ingest(tree("82bed04"), norm, 2)  # one historical unread-href refusal
        run(ROOT, "tools/verify/extract_adapter.py", norm, "-o", adapter)
        verify(norm, "-o", adapter)
        saved = ROOT / "results/astra/extract-diff/adapter-summary.json"
        if (adapter / "extract-summary.json").read_bytes() != saved.read_bytes():
            raise ValueError("adapter summary changed")
    elif name == "extract_review":
        draft = tree("41a4de9", "1b280c2")
        old, diff = tmp / "old.jsonl", tmp / "diff.jsonl"
        projected = tmp / "draft-adapter"
        run(draft, "tools/verify/extract.py", corpus, "--check", "--jsonl", old)
        # 41a4de9 predates file.lang. Its adapter and comparator share the draft contract.
        run(draft, "tools/verify/extract_adapter.py", norm, "-o", projected)
        run(draft, "tools/verify/extract_compare.py", projected, old, "--previous-refusals",
            tmp / "1b280c2/results/corpus/refusals.json", "--check", "--jsonl", diff)
        verify(corpus, "--diff-stream", diff)
    else:
        args = [corpus]
        if name in ("round6", "round5", "queue", "review"):
            args.append(pilot)
        elif name in ("scale", "timeline", "failclosed"):
            args.extend(["--pilot-xml", pilot])
            if name == "failclosed":
                args.insert(0, "79fb26a")
        elif name == "memory":
            args = ["79fb26a", pilot, "--unsplit", "1edf99b", "--split-done"]
        if archives is not None and name in NEEDS:
            args.extend(["--archives", archives])
        verify(*args)


def suite(corpus, pilot, archives, jobs=1, *, strict=False):
    pins = {rev[:7]: availability(ROOT, archives, rev) for rev in PINS}

    def group(names):
        results = Counter()
        with tempfile.TemporaryDirectory() as folder:
            for name in names:
                keys = NEEDS.get(name, ())
                missing = [k for k in keys if pins[k] == "missing"]
                invalid = [k for k in keys if pins[k] == "invalid"]
                if invalid:
                    status, detail = "FAIL", "invalid pinned tree " + ", ".join(invalid)
                elif missing:
                    status, detail = "SKIPPED", "needs pinned tree " + ", ".join(missing)
                elif name != names[0] and results["FAIL"] and not results["PASS"]:
                    status, detail = "FAIL", "failed prerequisite " + names[0]
                else:
                    try:
                        check(name, Path(folder), corpus, pilot, archives)
                        status, detail = "PASS", ""
                    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
                        status, detail = "FAIL", " ".join(str(error).split())
                print(f"{status} {name} {detail}".rstrip(), flush=True)
                results[status] += 1
        return results

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        totals = sum(pool.map(group, GROUPS), Counter())
    print(f'{totals["PASS"]} of {sum(totals.values())} passed, {totals["FAIL"]} failed, '
          f'{totals["SKIPPED"]} skipped')
    return int(totals["FAIL"] > 0 or (strict and totals["SKIPPED"] > 0))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", nargs="?", type=Path)
    ap.add_argument("--pilot-xml", type=Path, help="default pilot/xml beside the corpus")
    ap.add_argument("--archives", type=Path, help="use only this directory of pre-exported full commit trees")
    ap.add_argument("--jobs", type=int, default=1, help="independent groups to run concurrently")
    ap.add_argument("--strict", action="store_true", help="exit 1 on skips as well as failures")
    ap.add_argument("--list", action="store_true", help="list each check and its full commit pins")
    args = ap.parse_args()
    if args.list:
        for group in GROUPS:
            for name in group:
                print(name, *map(revision, NEEDS.get(name, ())))
        return 0
    if not args.corpus or args.jobs < 1:
        ap.error("supply the corpus directory and a positive job count")
    corpus = args.corpus.resolve()
    pilot = (args.pilot_xml or corpus.parent / "pilot/xml").resolve()
    return suite(corpus, pilot, args.archives.resolve() if args.archives else None, args.jobs,
                 strict=args.strict)


if __name__ == "__main__":
    sys.exit(main())
