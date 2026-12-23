"""Exercise the Linux worker's actual catalog/validation semantics, not timings."""

import platform
import re

import pytest

from ocf_tools import utils
from ocf_tools.paths import REPO_ROOT
from tools import benchmark_yaml_cache as benchmark

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(platform.system() != "Linux", reason="Linux RSS diagnostic"),
]


def test_real_worker_cache_capacity_does_not_change_catalog_or_validation(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)
    # worker owns its parser cache in CLI subprocesses. Restore the original
    # parser after this in-process test so concurrent suites are not affected.
    monkeypatch.setattr(utils, "_parsed_yaml", utils._parsed_yaml)
    small = benchmark.worker(128)
    large = benchmark.worker(512)
    for field in ("catalog_fingerprint", "validation_digest", "errors", "warnings", "locales"):
        assert small[field] == large[field]
    for result in (small, large):
        assert set(result["phases"]) == set(benchmark.PHASES)
        assert re.fullmatch("[a-f0-9]{64}", result["catalog_fingerprint"])
        assert re.fullmatch("[a-f0-9]{64}", result["validation_digest"])
        assert set(result["locales"]) >= {"en-US", "es", "pt-BR"}
        for phase in result["phases"].values():
            assert 0 <= phase["entries"] <= result["capacity"]
            assert phase["hits"] >= 0 and phase["misses"] >= 0
            assert phase["peak_rss_kib"] > 0


def test_real_worker_rejects_wrong_import_checkout(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError, match="did not import the selected checkout"):
        benchmark.worker(256)
