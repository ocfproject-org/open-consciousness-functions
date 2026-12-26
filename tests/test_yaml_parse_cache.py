"""Content-keyed YAML cache remains bounded, fresh and safe."""

from __future__ import annotations

import os

import pytest
import yaml
from ocf_tools import utils
from ocf_tools.indexes import load_yaml_file
from ocf_tools.locale import LocaleCatalog
from ocf_tools.utils import OCFError

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_yaml_cache():
    utils._parsed_yaml.cache_clear()
    try:
        yield
    finally:
        utils._parsed_yaml.cache_clear()


def test_current_locale_working_set_fits_without_reparsing():
    # Exercise the actual complete catalog, not a synthetic approximation of
    # the older three-locale working set. Keep this deterministic (cache keys
    # and misses, not wall-clock thresholds).
    first = LocaleCatalog()
    assert set(first.packs) >= {"en-US", "es", "fr", "pt-BR"}
    assert not first.problems
    cold = utils._parsed_yaml.cache_info()
    assert cold.maxsize == 512
    assert 256 < cold.misses == cold.currsize < cold.maxsize
    second = LocaleCatalog()
    assert second.problems == first.problems
    for tag in first.packs:
        assert second.packs[tag].manifest == first.packs[tag].manifest
        assert second.packs[tag].localized_functions == first.packs[tag].localized_functions
        assert second.packs[tag].entries == first.packs[tag].entries
    warm = utils._parsed_yaml.cache_info()
    assert warm.hits > cold.hits
    assert warm.misses == cold.misses


def test_four_locale_cache_remains_bounded_and_evicts_least_recent_input():
    capacity = 512
    documents = [f"resource: {index}\n" for index in range(capacity + 1)]
    for index, document in enumerate(documents):
        assert utils.yaml_safe_load(document) == {"resource": index}
    full = utils._parsed_yaml.cache_info()
    assert full.maxsize == full.currsize == capacity
    assert full.misses == capacity + 1
    assert utils.yaml_safe_load(documents[0]) == {"resource": 0}
    assert utils._parsed_yaml.cache_info().misses == full.misses + 1


def test_cached_nested_data_remains_independently_mutable():
    text = "record:\n  items:\n    - text: original\n"
    first = utils.yaml_safe_load(text)
    first["record"]["items"][0]["text"] = "mutated"
    first["record"]["items"].append({"text": "extra"})
    second = utils.yaml_safe_load(text)
    assert second == {"record": {"items": [{"text": "original"}]}}
    assert first["record"] is not second["record"]
    assert utils._parsed_yaml.cache_info().hits == 1


def test_invalid_duplicate_mapping_is_not_cached_or_reused(tmp_path):
    source = tmp_path / "locale.yaml"
    invalid = "record:\n  text: first\n  text: second\n"
    source.write_text(invalid, encoding="utf-8")
    for _ in range(2):
        with pytest.raises(OCFError, match="duplicate key"):
            load_yaml_file(source)
    invalid_info = utils._parsed_yaml.cache_info()
    assert invalid_info.misses == 2
    assert invalid_info.currsize == 0
    source.write_text("record:\n  text: repaired\n", encoding="utf-8")
    assert load_yaml_file(source) == {"record": {"text": "repaired"}}
    with pytest.raises(yaml.YAMLError, match="duplicate key"):
        utils.yaml_safe_load(invalid)


def test_same_length_file_edit_with_original_mtime_reads_new_content(tmp_path):
    source = tmp_path / "locale.yaml"
    source.write_bytes(b"text: first\n")
    assert load_yaml_file(source) == {"text": "first"}
    original = source.stat()
    source.write_bytes(b"text: other\n")
    os.utime(source, ns=(original.st_atime_ns, original.st_mtime_ns))
    edited = source.stat()
    assert edited.st_size == original.st_size
    assert edited.st_mtime_ns == original.st_mtime_ns
    assert load_yaml_file(source) == {"text": "other"}
    assert utils._parsed_yaml.cache_info().misses == 2


def test_large_yaml_input_still_bypasses_cache():
    prefix = "text: "
    limit = 262144
    payload = "x" * (limit - len(prefix))
    assert utils.yaml_safe_load(prefix + payload) == {"text": payload}
    cached = utils._parsed_yaml.cache_info()
    assert cached.misses == cached.currsize == 1
    large = payload + "x"
    assert utils.yaml_safe_load(prefix + large) == {"text": large}
    assert utils._parsed_yaml.cache_info() == cached
