"""Exact default state selection tolerates only the deliberately withheld pair."""

import hashlib
from shutil import copy2, copytree

import pytest
import yaml
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_state_text_preview import (
    _WITHHELD,
    _preview_state_text,
    preview_state_text,
)
from ocf_tools.utils import OCFError

_NAME = "shared-session-003.yaml"
_REVISION = "OCF-SHARED-SESSION-003"
_KEYS = ("hplus.shared.focus11.open.prepare", "hplus.shared.focus11.close")


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_default_selection_uses_the_exact_local_state_authority(locale):
    value = _preview_state_text(locale, _NAME, _REVISION, selected_keys=_KEYS)
    assert value["status"] == "provisional"
    assert value["locale"] == locale
    assert value["official_audio_available"] is value["production_authorized"] is False
    assert value["source"]["selected_keys"] == list(_KEYS)
    assert (
        value["source"]["comparison_sha256"]
        == hashlib.sha256((REPO_ROOT / "locales/en-US" / _NAME).read_bytes()).hexdigest()
    )
    assert (
        value["cue_source"]["sha256"]
        == hashlib.sha256((REPO_ROOT / "locales" / locale / _NAME).read_bytes()).hexdigest()
    )
    assert [row["key"] for row in value["entries"]] == list(_KEYS)
    for row, role in zip(value["entries"], ("open", "close"), strict=True):
        assert row["references"] == [
            {"symbol": "state.access." + role, "id": "OCF-SHARED-CUE-ACCESS-" + role.upper()}
        ]
        assert "{{" not in row["text"] and "Plus" not in row["text"]
    with pytest.raises(OCFError, match="complete exact-locale"):
        preview_state_text(locale, _NAME, _REVISION)


@pytest.mark.parametrize("key", sorted(_WITHHELD))
def test_named_affirmations_cannot_enter_the_default_selection(key):
    with pytest.raises(OCFError, match="unavailable shared narration"):
        _preview_state_text("es", _NAME, _REVISION, selected_keys=(key,))


@pytest.fixture
def draft_tree(tmp_path):
    for relative in ("locales/en-US", "docs/locale-conventions"):
        copytree(REPO_ROOT / relative, tmp_path / relative)
    registry = "function-content/shared-state-cues.yaml"
    (tmp_path / registry).parent.mkdir()
    copy2(REPO_ROOT / registry, tmp_path / registry)
    local = tmp_path / "locales/es"
    local.mkdir()
    path = local / _NAME
    copy2(REPO_ROOT / "locales/es" / _NAME, path)
    return tmp_path, path


@pytest.mark.parametrize(
    "change", ["omit", "extra", "order", "locale", "role", "english", "prefix", "cue"]
)
def test_exact_subset_rejects_other_structural_or_cue_changes(draft_tree, change):
    root, path = draft_tree
    draft = yaml.safe_load(path.read_bytes())
    entries = draft["entries"]
    if change == "omit":
        del entries["hplus.shared.body-comfort"]
    elif change == "extra":
        entries["unexpected.key"] = {"text": "Unexpected"}
    elif change == "order":
        key = next(iter(entries))
        entries[key] = entries.pop(key)
    elif change == "locale":
        draft["locale"] = "pt-BR"
    elif change == "role":
        entries[_KEYS[1]]["status"] = "reviewed"
    elif change == "english":
        entries["hplus.shared.state-cue.access-open"]["text"] = "Plus Eleven Access"
    elif change == "prefix":
        entries["hplus.shared.state-cue.access-close"]["text"] = "Cierra el acceso"
    elif change == "cue":
        entries[_KEYS[1]]["text"] = "Cierra. {{ state.access.open }}"
    path.write_text(yaml.safe_dump(draft, sort_keys=False, allow_unicode=True), encoding="utf-8")
    with pytest.raises(OCFError):
        _preview_state_text("es", _NAME, _REVISION, selected_keys=_KEYS, root=root)


def test_exact_revision_and_source_are_required():
    with pytest.raises(OCFError, match="exact primary shared-state"):
        _preview_state_text("es", _NAME, "OCF-SHARED-SESSION-002", selected_keys=_KEYS)
    with pytest.raises(OCFError):
        _preview_state_text("es-MX", _NAME, _REVISION, selected_keys=_KEYS)


@pytest.mark.parametrize(
    ("filename", "message"),
    [
        ("../shared-session-003.yaml", "canonical shared narration filename"),
        ("optional-preparation-003.yaml", "exact canonical resource"),
    ],
)
def test_public_state_preview_refuses_noncanonical_or_unrelated_resource(filename, message):
    with pytest.raises(OCFError, match=message):
        preview_state_text("es", filename, _REVISION)


def test_retained_spanish_state_draft_is_not_in_spoken_manifest():
    manifest = yaml.safe_load((REPO_ROOT / "locales/es/manifest.yaml").read_bytes())
    assert _NAME not in {row["file"] for row in manifest["resources"]}
