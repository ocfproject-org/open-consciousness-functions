"""Compare YAML parse cache capacities in fresh local Linux processes.

Use clean public Core checkouts pinned by full commit SHA. This optional
diagnostic does not alter runtime cache policy or establish a coverage gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

CAPACITIES = (128, 256, 512)
LABELS = ("baseline", "candidate")
REPLICATES = 3
PHASES = ("cold_catalog", "warm_catalog", "locale_validate_reuse")


def _digest(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def _catalog_fingerprint(catalog):
    return _digest(
        {
            tag: {
                "functions": pack.localized_functions,
                "entries": {key: asdict(value) for key, value in pack.entries.items()},
            }
            for tag, pack in catalog.packs.items()
        }
    )


def trial_order():
    for replicate in range(REPLICATES):
        capacities = CAPACITIES[replicate:] + CAPACITIES[:replicate]
        labels = LABELS if replicate % 2 == 0 else LABELS[::-1]
        for capacity in capacities:
            for label in labels:
                yield replicate, capacity, label


def _receipt(root, revision):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("a full pinned source revision is required")
    if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("select an exact repository checkout root")
    dirty = git("status", "--porcelain", "--untracked-files=all")
    if git("rev-parse", "HEAD") != revision or dirty:
        raise ValueError("checkout revision differs or working tree is dirty")
    return revision


def worker(capacity):
    if platform.system() != "Linux" or capacity not in CAPACITIES:
        raise ValueError("supported Linux cache trial required")
    import resource

    from ocf_tools import utils
    from ocf_tools.locale import LocaleCatalog
    from ocf_tools.validators import validate_locale_packs

    if not Path(utils.__file__).resolve().is_relative_to(Path.cwd() / "scripts"):
        raise RuntimeError("worker did not import the selected checkout")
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
    result = phase("locale_validate_reuse", lambda: validate_locale_packs(second))
    fingerprint = _catalog_fingerprint(second)
    if _catalog_fingerprint(first) != fingerprint or first.problems != second.problems:
        raise RuntimeError("cold and warm catalogs differ")
    issues = [asdict(issue) for issue in result.issues]
    for issue in issues:
        for key in ("target", "message"):
            issue[key] = str(issue[key]).replace(os.getcwd(), "<repo>")
    return {
        "capacity": capacity,
        "phases": phases,
        "catalog_fingerprint": fingerprint,
        "validation_digest": _digest(issues),
        "errors": len(result.errors),
        "warnings": len(result.warnings),
        "locales": second.locales(),
    }


def summarize(rows):
    expected = set(trial_order())
    actual = {(row["replicate"], row["capacity"], row["label"]) for row in rows}
    if actual != expected or len(rows) != len(expected):
        raise ValueError("incomplete or duplicate trial inventory")
    if any(set(row["phases"]) != set(PHASES) for row in rows):
        raise ValueError("unexpected benchmark phase inventory")
    summary = []
    for label in LABELS:
        signatures = {
            (
                row["catalog_fingerprint"],
                row["validation_digest"],
                row["errors"],
                row["warnings"],
                tuple(row["locales"]),
            )
            for row in rows
            if row["label"] == label
        }
        if len(signatures) != 1:
            raise ValueError(f"{label} semantics or validation changed between cache trials")
        for capacity in CAPACITIES:
            group = [row for row in rows if row["label"] == label and row["capacity"] == capacity]
            phases = {}
            for name in PHASES:
                values = [row["phases"][name] for row in group]
                phases[name] = {
                    "median_elapsed_s": statistics.median(v["elapsed_s"] for v in values),
                    "median_hits": statistics.median(v["hits"] for v in values),
                    "median_misses": statistics.median(v["misses"] for v in values),
                    "max_peak_rss_kib": max(v["peak_rss_kib"] for v in values),
                }
            summary.append({"label": label, "capacity": capacity, "phases": phases})
    return summary


def benchmark(roots, revisions, destination):
    if platform.system() != "Linux":
        raise ValueError("peak RSS diagnostic requires Linux")
    roots = {label: roots[label].resolve() for label in LABELS}
    destination = destination.resolve()
    if destination.exists() or any(destination.is_relative_to(root) for root in roots.values()):
        raise ValueError("choose a new output file outside both source checkouts")
    for label in LABELS:
        _receipt(roots[label], revisions[label])
    rows = []
    for replicate, capacity, label in trial_order():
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
        if row["capacity"] != capacity:
            raise ValueError("worker reported the wrong cache capacity")
        row.update(label=label, revision=revisions[label], replicate=replicate)
        rows.append(row)
    summary = summarize(rows)
    for label in LABELS:
        _receipt(roots[label], revisions[label])
    result = {
        "revisions": revisions,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "dependencies": {name: version(name) for name in ("PyYAML", "jsonschema", "referencing")},
        "trials": rows,
        "summary": summary,
    }
    _write_report(destination, result)


def _write_report(destination, result):
    # A failed write must not leave a truncated report at its final path.
    # Publish the flushed temporary file only if the requested name is unused.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=int, choices=CAPACITIES, help=argparse.SUPPRESS)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--baseline-revision")
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--candidate-revision")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker is not None:
        print(json.dumps(worker(args.worker)))
        return
    if not all(
        (
            args.baseline,
            args.baseline_revision,
            args.candidate,
            args.candidate_revision,
            args.output,
        )
    ):
        parser.error("both checkout roots, both full revisions and output are required")
    benchmark(
        {"baseline": args.baseline, "candidate": args.candidate},
        {"baseline": args.baseline_revision, "candidate": args.candidate_revision},
        args.output,
    )


if __name__ == "__main__":
    main()
