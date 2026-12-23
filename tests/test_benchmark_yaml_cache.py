"""Synthetic receipt tests; do not run real timed benchmark processes."""

import pytest

from tools import benchmark_yaml_cache as benchmark

pytestmark = pytest.mark.unit


def rows():
    return [
        {
            "replicate": replicate,
            "capacity": capacity,
            "label": label,
            "catalog_fingerprint": label + "-catalog",
            "validation_digest": label + "-validation",
            "errors": 0,
            "warnings": 1,
            "locales": ["en-US"],
            "phases": {
                phase: {
                    "elapsed_s": replicate + 1,
                    "hits": replicate + 2,
                    "misses": replicate + 3,
                    "entries": capacity,
                    "peak_rss_kib": 100 + replicate,
                }
                for phase in benchmark.PHASES
            },
        }
        for replicate, capacity, label in benchmark.trial_order()
    ]


def test_trial_order_rotates_capacities_and_checkouts():
    schedule = list(benchmark.trial_order())
    assert len(schedule) == len(set(schedule)) == 18
    for replicate, capacity in enumerate(benchmark.CAPACITIES):
        group = [row for row in schedule if row[0] == replicate]
        assert group[0] == (
            replicate,
            capacity,
            benchmark.LABELS[replicate % 2],
        )


def test_summary_retains_medians_peak_and_independent_checkout_signatures():
    summary = benchmark.summarize(rows())
    assert len(summary) == 6
    assert summary[0]["phases"]["cold_catalog"] == {
        "median_elapsed_s": 2,
        "median_hits": 3,
        "median_misses": 4,
        "max_peak_rss_kib": 102,
    }


@pytest.mark.parametrize("change", ["missing", "duplicate", "phase", "catalog", "validation"])
def test_summary_rejects_incomplete_or_semantically_changed_trials(change):
    data = rows()
    if change == "missing":
        data.pop()
    elif change == "duplicate":
        data[-1] = data[0]
    elif change == "phase":
        data[0]["phases"].pop("cold_catalog")
    elif change == "catalog":
        data[0]["catalog_fingerprint"] = "changed"
    else:
        data[0]["validation_digest"] = "changed"
    with pytest.raises(ValueError):
        benchmark.summarize(data)


def test_checkout_receipt_rejects_wrong_revision_and_dirty_state(tmp_path, monkeypatch):
    def git(argv, **kwargs):
        if "--show-toplevel" in argv:
            return str(tmp_path)
        if "HEAD" in argv:
            return "a" * 40
        return status

    monkeypatch.setattr(benchmark.subprocess, "check_output", git)
    status = ""
    assert benchmark._receipt(tmp_path, "a" * 40) == "a" * 40
    with pytest.raises(ValueError, match="full pinned"):
        benchmark._receipt(tmp_path, "main")
    with pytest.raises(ValueError, match="revision differs"):
        benchmark._receipt(tmp_path, "b" * 40)
    status = " M tracked.yaml"
    with pytest.raises(ValueError, match="dirty"):
        benchmark._receipt(tmp_path, "a" * 40)
