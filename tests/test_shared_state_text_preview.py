"""Exercise source-exact symbolic review without activating production speech."""

import hashlib
from shutil import copy2, copytree

import pytest
import yaml
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_state_text_preview import preview_state_text
from ocf_tools.utils import OCFError

_NAME = "shared-session-003.yaml"
_REVISION = "OCF-SHARED-SESSION-003"


def test_preview_resolves_exact_spanish_open_and_close_with_distinct_ids():
    result = preview_state_text("es", _NAME, _REVISION)
    assert result["locale"] == "es" and result["status"] == "provisional"
    assert result["official_audio_available"] is result["production_authorized"] is False
    assert result["cue_source"] == {
        "file": _NAME,
        "sha256": hashlib.sha256((REPO_ROOT / "locales/es" / _NAME).read_bytes()).hexdigest(),
    }
    rows = {entry["key"]: entry for entry in result["entries"]}
    assert len(rows) == 24
    for key, role, cue in (
        ("open.prepare", "open", "Activa el acceso a Once"),
        ("close", "close", "Activa el cierre del acceso a Once"),
    ):
        row = rows["hplus.shared.focus11." + key]
        assert row["references"] == [
            {"symbol": "state.access." + role, "id": "OCF-SHARED-CUE-ACCESS-" + role.upper()}
        ]
        assert cue in row["text"] and "{{" not in row["text"] and "Plus" not in row["text"]


@pytest.mark.parametrize(
    ("locale", "filename", "revision", "match"),
    [
        ("pt-BR", _NAME, _REVISION, "exact locale source"),
        ("es", _NAME, "OCF-SHARED-SESSION-002", "exact primary shared-state"),
        ("es", "../" + _NAME, _REVISION, "canonical shared narration filename"),
        ("es", "optional-preparation-003.yaml", _REVISION, "exact canonical resource"),
    ],
)
def test_preview_refuses_fallback_for_missing_or_unrelated_sources(
    locale, filename, revision, match
):
    with pytest.raises(OCFError, match=match):
        preview_state_text(locale, filename, revision)


@pytest.mark.parametrize(
    ("key", "replace", "match"),
    [
        ("hplus.shared.state-cue.access-open", "Plus Eleven Access", "unchanged English"),
        ("hplus.shared.state-cue.access-close", "Cierra el acceso", "does not start"),
        ("hplus.shared.focus11.close", "Cierra. {{ state.access.open }}", "changed or repeated"),
    ],
)
def test_preview_refuses_invalid_localized_cues(tmp_path, key, replace, match):
    # Worklists reject symlinked resource files; copy only canonical inputs.
    for relative in ("locales/en-US", "docs/locale-conventions"):
        copytree(REPO_ROOT / relative, tmp_path / relative)
    registry = "function-content/shared-state-cues.yaml"
    (tmp_path / registry).parent.mkdir()
    copy2(REPO_ROOT / registry, tmp_path / registry)
    es = tmp_path / "locales/es"
    es.mkdir()
    draft = yaml.safe_load((REPO_ROOT / "locales/es" / _NAME).read_bytes())
    draft["entries"][key]["text"] = replace
    (es / _NAME).write_text(
        yaml.safe_dump(draft, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(OCFError, match=match):
        preview_state_text("es", _NAME, _REVISION, root=tmp_path)
