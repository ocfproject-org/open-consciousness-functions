"""Unregistered shared draft words stay separate from playback."""

import hashlib

import pytest
import yaml
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_text_preview import preview_shared
from ocf_tools.utils import OCFError

_NAME = "hplus-waking-return.yaml"


def test_shared_closing_exports_actual_draft_without_renderer_metadata():
    result = preview_shared("es", _NAME)
    source = REPO_ROOT / "locales/es" / _NAME
    assert result["schema"] == "ocf-shared-text-preview/v1"
    assert result["locale"] == "es" and result["status"] == "provisional"
    assert result["production_authorized"] is result["official_audio_available"] is False
    assert result["source"] == {
        "file": _NAME,
        "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    (entry,) = result["entries"]
    assert set(entry) == {"key", "text", "variables"}
    assert "Abre los ojos." in entry["text"]
    assert LocaleCatalog().require("es").get(entry["key"]) is None


@pytest.mark.parametrize(
    ("locale", "name"),
    [("es-MX", _NAME), ("en-US", _NAME), ("pt-BR", _NAME), ("es", "../" + _NAME)],
)
def test_shared_preview_does_not_fallback_or_accept_paths(locale, name):
    with pytest.raises(OCFError):
        preview_shared(locale, name)


@pytest.mark.parametrize("change", ["omitted", "untranslated", "variable", "reviewed", "symlink"])
def test_shared_preview_refuses_incomplete_or_untrusted_source(tmp_path, change):
    locales = tmp_path / "locales"
    en, es = locales / "en-US", locales / "es"
    en.mkdir(parents=True)
    es.mkdir()
    for name in ("manifest.yaml", _NAME):
        (en / name).write_bytes((REPO_ROOT / "locales/en-US" / name).read_bytes())
    draft_path = es / _NAME
    source = REPO_ROOT / "locales/es" / _NAME
    draft = yaml.safe_load(source.read_bytes())
    entries = draft["entries"]
    key = next(iter(entries))
    if change == "omitted":
        del entries[key]
    elif change == "untranslated":
        entries[key]["text"] = yaml.safe_load((en / _NAME).read_bytes())["entries"][key]["text"]
    elif change == "variable":
        entries[key]["text"] = "Despierta, {name}."
    elif change == "reviewed":
        entries[key]["status"] = "reviewed"
    if change == "symlink":
        draft_path.symlink_to(source)
    else:
        draft_path.write_text(yaml.safe_dump(draft), encoding="utf-8")
    with pytest.raises(OCFError):
        preview_shared("es", _NAME, root=tmp_path)


def test_preview_preserves_literal_variable_without_rendering(tmp_path):
    locales = tmp_path / "locales"
    en, es = locales / "en-US", locales / "es"
    en.mkdir(parents=True)
    es.mkdir()
    name = "hplus-focus10.yaml"
    stock = REPO_ROOT / "locales/en-US"
    (en / "manifest.yaml").write_bytes((stock / "manifest.yaml").read_bytes())
    (en / name).write_bytes((stock / name).read_bytes())
    draft = yaml.safe_load((stock / name).read_bytes())
    draft["locale"] = "es"
    for key, item in draft["entries"].items():
        item["status"] = "draft"
        if key != "hplus.shared.focus10.count":
            item["text"] = "Texto de prueba."
    (es / name).write_text(yaml.safe_dump(draft, sort_keys=False), encoding="utf-8")
    result = preview_shared("es", name, root=tmp_path)
    assert result["entries"][1] == {
        "key": "hplus.shared.focus10.count",
        "text": "{count}",
        "variables": ["count"],
    }


def test_preview_does_not_guess_shared_revision():
    with pytest.raises(OCFError, match="non-revisioned"):
        preview_shared("es", "shared-session-003.yaml")


@pytest.mark.parametrize(
    "revision", ["OCF-RELAXATION-LONG-002", "OCF-SHARED-SESSION-002", "wrong-revision"]
)
def test_long_relaxation_does_not_fallback_to_an_alias_or_wrong_revision(revision):
    with pytest.raises(OCFError, match="exact primary revision"):
        preview_shared("es", "relaxation-long-002.yaml", revision=revision)


def test_long_relaxation_preview_pins_exact_locale_and_primary_revision():
    name = "relaxation-long-002.yaml"
    revision = "OCF-SHARED-SESSION-003"
    result = preview_shared("es", name, revision=revision)
    locale_root = REPO_ROOT / "locales"
    assert result["schema"] == "ocf-shared-text-preview/v2"
    assert result["source"] == {
        "file": name,
        "sha256": hashlib.sha256((locale_root / "es" / name).read_bytes()).hexdigest(),
        "revision": revision,
        "comparison_sha256": hashlib.sha256(
            (locale_root / "en-US" / name).read_bytes()
        ).hexdigest(),
        "translation_source_verified": False,
    }
    assert result["status"] == "provisional"
    assert result["official_audio_available"] is result["production_authorized"] is False
    assert len(result["entries"]) == 11
    assert result["entries"][1]["text"].startswith("Uno.\n")
    assert result["entries"][-1]["text"].startswith("Diez.\n")
    with pytest.raises(OCFError, match="exact locale source file"):
        preview_shared("pt-BR", name, revision=revision)


def test_preview_keeps_symbolic_dependencies_blocked():
    with pytest.raises(OCFError, match="symbolic cues are not available"):
        preview_shared("es", "optional-preparation-003.yaml")


def test_same_revision_english_prose_edit_is_not_translation_provenance(tmp_path):
    name = "relaxation-long-002.yaml"
    revision = "OCF-SHARED-SESSION-003"
    stock = REPO_ROOT / "locales"
    en, es = tmp_path / "locales/en-US", tmp_path / "locales/es"
    en.mkdir(parents=True)
    es.mkdir(parents=True)
    for relative in ("en-US/manifest.yaml", f"en-US/{name}", f"es/{name}"):
        (tmp_path / "locales" / relative).write_bytes((stock / relative).read_bytes())

    first = preview_shared("es", name, revision=revision, root=tmp_path)
    original = en / name
    wording = original.read_text(encoding="utf-8")
    old = "You can close your eyes or let your gaze rest softly."
    assert old in wording
    original.write_text(wording.replace(old, "Keep your gaze gently lowered."), encoding="utf-8")
    second = preview_shared("es", name, revision=revision, root=tmp_path)

    assert first["entries"] == second["entries"]
    assert first["source"]["sha256"] == second["source"]["sha256"]
    assert first["source"]["comparison_sha256"] != second["source"]["comparison_sha256"]
    assert first["source"]["revision"] == second["source"]["revision"] == revision
    assert first["source"]["translation_source_verified"] is False
    assert second["source"]["translation_source_verified"] is False
