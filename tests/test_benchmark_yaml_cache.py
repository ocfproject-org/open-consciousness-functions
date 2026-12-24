"""Synthetic receipt tests; do not run real timed benchmark processes."""

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from tools import benchmark_yaml_cache as benchmark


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


@pytest.mark.unit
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


@pytest.mark.unit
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
@pytest.mark.unit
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


@pytest.mark.unit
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


@pytest.fixture
def checkouts(tmp_path):
    """Real clean local Git receipts, never touching the actual project checkout."""
    roots, revisions = {}, {}
    for label in benchmark.LABELS:
        root = tmp_path / label
        root.mkdir()
        subprocess.run(["git", "init", "-q", "--template="], cwd=root, check=True)
        (root / "source.yaml").write_text(f"source: {label}\n", encoding="utf-8")
        subprocess.run(["git", "add", "source.yaml"], cwd=root, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Benchmark Test",
                "-c",
                "user.email=benchmark-test@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-qm",
                "fixture source",
            ],
            cwd=root,
            check=True,
        )
        roots[label] = root.resolve()
        revisions[label] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
    return roots, revisions


def mock_workers(monkeypatch, roots, *, failure=None, output=None):
    """Intercept only timed workers; Git pre/postflight remains a real subprocess."""
    actual_run = subprocess.run
    expected = rows()
    calls = []

    def run(argv, *args, **kwargs):
        if "--worker" not in argv:
            return actual_run(argv, *args, **kwargs)
        row = expected[len(calls)]
        root = roots[row["label"]]
        assert argv == [
            sys.executable,
            str(Path(benchmark.__file__).resolve()),
            "--worker",
            str(row["capacity"]),
        ]
        assert kwargs["cwd"] == root
        assert kwargs["env"]["PYTHONPATH"] == str(root / "scripts")
        assert kwargs["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
        assert kwargs["env"]["PYTHONHASHSEED"] == "0"
        assert kwargs["check"] is kwargs["capture_output"] is kwargs["text"] is True
        assert kwargs["timeout"] == 180
        calls.append(row)
        if failure == "process":
            raise subprocess.CalledProcessError(2, argv)
        if failure == "timeout":
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if failure == "invalid-json":
            return SimpleNamespace(stdout="not JSON")
        if len(calls) == len(expected):
            if failure == "dirty":
                (roots["candidate"] / "source.yaml").write_text("changed\n", encoding="utf-8")
            elif failure == "race":
                output.write_text("another process owns this report\n", encoding="utf-8")
        data = {key: value for key, value in row.items() if key not in ("label", "replicate")}
        if failure == "capacity":
            data["capacity"] = 999
        return SimpleNamespace(stdout=json.dumps(data))

    monkeypatch.setattr(benchmark.platform, "system", lambda: "Linux")
    monkeypatch.setattr(benchmark.subprocess, "run", run)
    return calls


@pytest.mark.integration
def test_benchmark_report_has_exact_trials_receipts_and_refuses_overwrite(
    tmp_path, monkeypatch, checkouts
):
    roots, revisions = checkouts
    output = tmp_path / "report.json"
    calls = mock_workers(monkeypatch, roots)
    benchmark.benchmark(roots, revisions, output)
    assert len(calls) == 18
    original_bytes = output.read_bytes()
    report = json.loads(original_bytes)
    assert report["revisions"] == revisions
    assert report["trials"] == [{**row, "revision": revisions[row["label"]]} for row in rows()]
    assert report["summary"] == benchmark.summarize(report["trials"])
    assert set(report["dependencies"]) == {"PyYAML", "jsonschema", "referencing"}
    with pytest.raises(ValueError, match="new output file"):
        benchmark.benchmark(roots, revisions, output)
    assert output.read_bytes() == original_bytes
    assert len(calls) == 18


@pytest.mark.integration
def test_benchmark_refuses_nested_source_and_non_linux_before_workers(monkeypatch, checkouts):
    roots, revisions = checkouts
    calls = mock_workers(monkeypatch, roots)
    with pytest.raises(ValueError, match="outside both source checkouts"):
        benchmark.benchmark(roots, revisions, roots["baseline"] / "report.json")
    with pytest.raises(ValueError, match="exact repository checkout root"):
        nested = roots["baseline"] / "nested"
        nested.mkdir()
        benchmark._receipt(nested, revisions["baseline"])
    monkeypatch.setattr(benchmark.platform, "system", lambda: "Windows")
    with pytest.raises(ValueError, match="requires Linux"):
        benchmark.benchmark(roots, revisions, roots["baseline"] / "report.json")
    assert not calls


@pytest.mark.parametrize(
    ("failure", "error", "message"),
    [
        ("process", subprocess.CalledProcessError, "non-zero exit"),
        ("timeout", subprocess.TimeoutExpired, "timed out"),
        ("invalid-json", json.JSONDecodeError, "Expecting value"),
        ("capacity", ValueError, "wrong cache capacity"),
        ("dirty", ValueError, "working tree is dirty"),
    ],
)
@pytest.mark.integration
def test_failed_worker_or_postflight_source_drift_never_creates_report(
    tmp_path, monkeypatch, checkouts, failure, error, message
):
    roots, revisions = checkouts
    output = tmp_path / "report.json"
    calls = mock_workers(monkeypatch, roots, failure=failure)
    with pytest.raises(error, match=message):
        benchmark.benchmark(roots, revisions, output)
    assert not output.exists()
    assert len(calls) == (18 if failure == "dirty" else 1)


@pytest.mark.integration
def test_benchmark_preserves_report_created_during_workers(tmp_path, monkeypatch, checkouts):
    roots, revisions = checkouts
    output = tmp_path / "report.json"
    calls = mock_workers(monkeypatch, roots, failure="race", output=output)
    with pytest.raises(FileExistsError):
        benchmark.benchmark(roots, revisions, output)
    assert len(calls) == 18
    assert output.read_text(encoding="utf-8") == "another process owns this report\n"
    assert not list(tmp_path.glob(".report.json.*.tmp"))


@pytest.mark.parametrize(("system", "capacity"), [("Linux", 999), ("Windows", 256)])
@pytest.mark.unit
def test_worker_rejects_unsupported_capacity_or_platform(monkeypatch, system, capacity):
    monkeypatch.setattr(benchmark.platform, "system", lambda: system)
    with pytest.raises(ValueError, match="supported Linux cache trial"):
        benchmark.worker(capacity)


@pytest.mark.unit
def test_report_write_failure_leaves_neither_partial_result_nor_temp(tmp_path, monkeypatch):
    output = tmp_path / "report.json"

    def broken_dump(result, stream, **kwargs):
        stream.write('{"incomplete":')
        raise OSError("simulated full disk")

    monkeypatch.setattr(benchmark.json, "dump", broken_dump)
    with pytest.raises(OSError, match="full disk"):
        benchmark._write_report(output, {"answer": 42})
    assert not output.exists()
    assert not list(tmp_path.glob(".report.json.*.tmp"))


@pytest.mark.unit
def test_report_rejects_non_json_number_without_leaving_incomplete_file(tmp_path):
    output = tmp_path / "report.json"
    with pytest.raises(ValueError, match="Out of range float"):
        benchmark._write_report(output, {"elapsed_s": float("nan")})
    assert not output.exists()
    assert not list(tmp_path.glob(".report.json.*.tmp"))
