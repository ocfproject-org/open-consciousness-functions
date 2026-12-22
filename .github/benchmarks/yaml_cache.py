"""Temporary Linux-only diagnostic for the locale YAML parse cache.

Each trial uses a new Python process so cache state and peak RSS are isolated.
This is not a coverage gate or a change to runtime policy.
"""
from __future__ import annotations

import hashlib
import json
import os
import resource
import statistics
import subprocess
import sys
import time
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

CAPACITIES = (128, 256, 512)
LABELS = ("baseline", "candidate")
REVISIONS = {
    "baseline": "d529f5e93f464b116909a37210ad01dbafd89ed7",
    "candidate": "a817b4e93fd777eb7393dbdadb830ff251089863",
}


def worker(capacity: int) -> None:
    from ocf_tools import utils
    from ocf_tools.locale import LocaleCatalog
    from ocf_tools.validators import validate_locale_packs

    utils._parsed_yaml = lru_cache(maxsize=capacity)(utils._parsed_yaml.__wrapped__)
    phases = {}

    def phase(name, action):
        before = utils._parsed_yaml.cache_info()
        start = time.perf_counter()
        value = action()
        elapsed = time.perf_counter() - start
        after = utils._parsed_yaml.cache_info()
        phases[name] = {
            "elapsed_s": elapsed,
            "hits": after.hits - before.hits,
            "misses": after.misses - before.misses,
            "entries": after.currsize,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        return value

    first = phase("cold_catalog", LocaleCatalog)
    second = phase("warm_catalog", LocaleCatalog)
    if first.locales() != second.locales() or first.problems != second.problems:
        raise RuntimeError("cold and warm catalogs differ")
    result = phase("locale_validate_reuse", lambda: validate_locale_packs(second))
    issues = [asdict(issue) for issue in result.issues]
    for issue in issues:
        for key in ("target", "message"):
            issue[key] = issue[key].replace(os.getcwd(), "<repo>")
    digest = hashlib.sha256(
        json.dumps(issues, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    print(json.dumps({
        "capacity": capacity,
        "phases": phases,
        "validation_digest": digest,
        "errors": len(result.errors),
        "warnings": len(result.warnings),
        "locales": second.locales(),
    }), flush=True)


def benchmark(baseline: Path, candidate: Path, destination: Path) -> None:
    roots = {"baseline": baseline.resolve(), "candidate": candidate.resolve()}
    for label, root in roots.items():
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        if revision != REVISIONS[label]:
            raise RuntimeError(f"{label} checkout has unexpected revision {revision}")

    rows = []
    # Rotate cache-size order and alternate checkout order to reduce run-order bias.
    for replicate in range(3):
        capacities = CAPACITIES[replicate:] + CAPACITIES[:replicate]
        labels = LABELS if replicate % 2 == 0 else LABELS[::-1]
        for capacity in capacities:
            for label in labels:
                root = roots[label]
                env = {
                    **os.environ,
                    "PYTHONPATH": str(root / "scripts"),
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONHASHSEED": "0",
                }
                completed = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), "--worker", str(capacity)],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=180,
                )
                row = json.loads(completed.stdout)
                row.update(label=label, revision=REVISIONS[label], replicate=replicate)
                rows.append(row)
                print(json.dumps(row, sort_keys=True), flush=True)

    # Require identical validation signatures within each pinned checkout across
    # all capacities/replicates, without assuming translation data match baseline.
    for label in LABELS:
        signatures = {
            (r["validation_digest"], r["errors"], r["warnings"], tuple(r["locales"]))
            for r in rows if r["label"] == label
        }
        if len(signatures) != 1:
            raise RuntimeError(f"{label} validation changed between cache trials")

    summary = []
    for label in LABELS:
        for capacity in CAPACITIES:
            group = [r for r in rows if r["label"] == label and r["capacity"] == capacity]
            phases = {}
            for name in group[0]["phases"]:
                values = [r["phases"][name] for r in group]
                phases[name] = {
                    "median_elapsed_s": statistics.median(v["elapsed_s"] for v in values),
                    "median_hits": statistics.median(v["hits"] for v in values),
                    "median_misses": statistics.median(v["misses"] for v in values),
                    "max_peak_rss_kib": max(v["peak_rss_kib"] for v in values),
                }
            summary.append({"label": label, "capacity": capacity, "phases": phases})
    print(json.dumps({"median_summary": summary}, sort_keys=True), flush=True)
    destination.write_text(json.dumps(
        {"revisions": REVISIONS, "trials": rows, "summary": summary}, indent=2
    ) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(int(sys.argv[2]))
    elif len(sys.argv) == 4:
        benchmark(*(Path(arg) for arg in sys.argv[1:]))
    else:
        raise SystemExit("usage: yaml_cache.py BASELINE CANDIDATE RESULTS_JSON")
