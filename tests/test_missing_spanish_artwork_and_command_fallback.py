"""A missing locale function may have labeled UI fallback, never spoken fallback."""

from pathlib import Path

import pytest

from ocf_tools import artwork
from ocf_tools.command_docs import build_command_index, render_command_index
from ocf_tools.locale import LocaleCatalog
from ocf_tools.utils import OCFError

_FUNCTION = "OCF-SLP-005"


@pytest.fixture
def missing_spanish_function():
    catalog = LocaleCatalog()
    pack = catalog.require("es")
    # Isolated catalog fixture; no change to the real translated source.
    pack.localized_functions.pop(_FUNCTION)
    pack.localized_function_files.pop(_FUNCTION)
    for key in list(pack.entries):
        if key.startswith(
            ("hplus.function.ocf-slp-005.", "functions.ocf-slp-005.", "commands.ocf-cmd-slp-005-")
        ):
            del pack.entries[key]
    return catalog


def test_missing_sleep_easy_command_display_fallback_is_not_spoken(missing_spanish_function):
    index = build_command_index("es", catalog=missing_spanish_function)
    function = next(item for item in index["functions"] if item["function_id"] == _FUNCTION)
    activation = next(item for item in function["commands"] if item["designation"] == "primary")
    cue = activation["cue_presentation"]
    assert activation["id"] == "OCF-CMD-SLP-005-PRIMARY"
    assert activation["phrase"] == "PLUS-SLEEP EASY"
    assert cue["display_locale"] == "en-US"
    assert cue["display_fallback"] is True
    assert cue["spoken_cue"] is None
    assert cue["binding_status"] == "requires-locale-review"
    assert "PLUS-SLEEP EASY" in render_command_index(index)


def test_missing_sleep_easy_artwork_fallback_stays_diagnostic(
    tmp_path, monkeypatch, missing_spanish_function
):
    pytest.importorskip("PIL")
    pytest.importorskip("fontTools")
    monkeypatch.setenv("OCF_WORK_DIR", str(tmp_path / "work"))
    monkeypatch.setattr(artwork, "LocaleCatalog", lambda: missing_spanish_function)
    kwargs = {"locale": "es", "resolution": 800, "dry_run": True}

    report = artwork.generate_cover(_FUNCTION, strict_locale=False, **kwargs)
    settings = report["settings"]
    assert settings["title"] == "Sleep Easy"
    assert settings["title_resolution"]["resolved_locale"] == "en-US"
    assert settings["title_resolution"]["fallback"] is True
    assert (
        settings["title_resolution"].get("fallback_reason") != "bundled-font-lacks-preview-glyphs"
    )
    cue = settings["function_content"]["primary"]
    assert cue["display_cue"] == "PLUS-SLEEP EASY"
    assert cue["spoken_cue"] is None
    assert cue["display_resolution"]["fallback"] is True
    assert report["human_approval"] is None
    assert not Path(report["path"]).exists()

    with pytest.raises(OCFError, match="strict artwork title cannot silently fall back"):
        artwork.generate_cover(_FUNCTION, strict_locale=True, **kwargs)
