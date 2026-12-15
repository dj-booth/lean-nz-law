"""Turn a `bench_pilot.py` work folder into results/pilot/lean-build-<sha>.json,
with one row per Act and one per check part. Wrote
results/pilot/lean-build-fdaadd5.json (docs/PILOT-claude.md, AUDIT-4 item 3).

usage: lean_build_json.py <bench work dir> <sha> <out.json>
"""
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

work, sha, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
census = {row["id"]: row for row in json.loads((work / "census.json").read_text())}
builds = [json.loads(line) for line in (work / "build.jsonl").read_text().splitlines() if line.strip()]
# Ask the toolchain of the bench's Lean project (elan picks it from lean-toolchain).
project = work / "proj" if (work / "proj").is_dir() else Path(__file__).resolve().parents[2]
lean = subprocess.run(["lean", "--version"], cwd=project, capture_output=True, text=True).stdout.strip()


def brief(build):
    return {"rc": build["rc"], "wall_s": build["wall_s"], "peak_rss_mb": build["peak_rss_mb"],
            "kernel_s": build.get("profile_s", {}).get("type checking")}


acts = []
for row in sorted(census.values(), key=lambda item: -item["rows"]):
    data = next(b for b in builds if b["kind"] == "data" and b["module"] == row["module"])
    check = next(b for b in builds if b["kind"] == "check" and b["module"] == row["module"])
    parts = [b for b in builds if b["kind"] == "check-part" and b["module"] == row["module"]]
    entry = {
        "title": row["title"], "id": row["id"], "module": row["module"],
        "target_rows": row["rows"], "row_chunks": row["prov_chunks"],
        "internal_claims": row["int_refs"], "external_claims": row["ext_refs"], "ref_chunks": row["ref_chunks"],
        "imported_target_instruments": len(row["imports"]), "hint_misses": len(row["hint_misses"]),
        "present_targets_missing_their_hint": row["present_targets_missing_their_hint"],
        "data": {key: value for key, value in brief(data).items() if key != "kernel_s"},
        "check": brief(check),
    }
    if parts:
        entry["check_parts"] = [{"part": b["part"], **brief(b)} for b in parts]
        entry["check_max_peak_rss_mb"] = max([check["peak_rss_mb"]] + [b["peak_rss_mb"] for b in parts])
        entry["check_wall_s_with_parts"] = round(check["wall_s"] + sum(b["wall_s"] for b in parts), 1)
    acts.append(entry)


def peak(act):
    return max(act["data"]["peak_rss_mb"], act.get("check_max_peak_rss_mb", act["check"]["peak_rss_mb"]))


payload = {
    "what": "Kernel build of the generated Lean for the 25 pilot Acts, one Lean process per module, "
            "with check modules of more than 12 reference chunks split into part modules (AUDIT-4 item 3)",
    "generator": f"tools/nzlaw/generate.py at {sha} (PROV_CHUNK 250, REF_CHUNK 250, REF_CHUNKS_PER_MODULE 12)",
    "command": "python3 docs/review/bench_pilot.py <pilot xml dir> <work dir> --limit-mb 6144 --no-search-cost",
    "machine": f"{platform.system()} {platform.machine()}, {os.cpu_count()} CPUs, shared; {lean}",
    "memory_guard_mb": 6144,
    "peak_rss": "ru_maxrss of the lean process (os.wait4); each data module is built first, then each "
                "check module, its parts first, each part in its own process",
    "linux": "not measured in this run",
    "totals": {
        "acts": len(acts),
        "acts_kernel_checked": sum(1 for act in acts if act["check"]["rc"] == 0
                                   and all(part["rc"] == 0 for part in act.get("check_parts", []))),
        "split_acts": sum(1 for act in acts if "check_parts" in act),
        "check_part_modules": sum(len(act.get("check_parts", [])) for act in acts),
        "target_rows": sum(act["target_rows"] for act in acts),
        "internal_claims": sum(act["internal_claims"] for act in acts),
        "external_claims": sum(act["external_claims"] for act in acts),
        "hint_misses": sum(act["hint_misses"] for act in acts),
        "present_targets_missing_their_hint": sum(act["present_targets_missing_their_hint"] for act in acts),
        "max_peak_rss_mb": max(peak(act) for act in acts),
        "data_wall_s": round(sum(act["data"]["wall_s"] for act in acts), 1),
        "check_wall_s": round(sum(act.get("check_wall_s_with_parts", act["check"]["wall_s"]) for act in acts), 1),
    },
    "acts": acts,
}
out.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps(payload["totals"]))
