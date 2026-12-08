"""Clients share canonical text without teaching or rendering an English fallback."""

import hashlib
import json
from pathlib import Path

import pytest
from ocf_tools.commands import localized_cue
from ocf_tools.function_text_preview import main, preview_function
from ocf_tools.indexes import load_function_by_id
from ocf_tools.locale import LocaleCatalog, LocalizationError
from ocf_tools.public_site_export import export_data
from ocf_tools.utils import OCFError

FUNCTION = "OCF-BOD-010"
FOOD_LESS = "OCF-CMD-BOD-010-FOOD-LESS"


@pytest.fixture(scope="module")
def catalog():
    return LocaleCatalog()


@pytest.mark.integration
@pytest.mark.parametrize(
    ("locale", "food_less"),
    [
        ("es", "Activa el modo de menor retención"),
        ("pt-BR", "Ative o modo de menor retenção"),
    ],
)
def test_canonical_text_preview_is_not_renderable_or_a_recording(catalog, locale, food_less):
    data = preview_function(locale, FUNCTION, catalog=catalog)
    assert set(data) == {
        "schema",
        "status",
        "scope",
        "production_authorized",
        "official_audio_available",
        "locale",
        "function_id",
        "source",
        "guide",
        "script_sections",
    }
    assert data["schema"] == "ocf-function-text-preview/v1"
    assert data["status"] == "provisional"
    assert data["scope"] == "function-sections-only"
    assert not data["production_authorized"] and not data["official_audio_available"]
    assert data["locale"] == locale and data["function_id"] == FUNCTION
    pack = catalog.require(locale)
    file = Path(pack.path) / pack.localized_function_files[FUNCTION]
    assert data["source"] == {
        "file": file.name,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    }
    cmds = {row["id"]: row for row in data["guide"]["commands"]}
    assert len(cmds) == 2 and cmds[FOOD_LESS]["spoken_cue"] == food_less
    assert cmds[FOOD_LESS]["display_cue"] == food_less.upper()
    assert [row["role"] for row in data["script_sections"]] == ["opener", "function-body", "closer"]
    assert [row["repetitions"] for row in data["script_sections"]] == [1, 4, 1]
    text = " ".join(row["text"] for row in data["script_sections"])
    assert food_less in text and "Plus Food Less" not in text and "{{" not in text
    assert all(set(s) == {"key", "role", "repetitions", "text"} for s in data["script_sections"])
    record = load_function_by_id(FUNCTION)
    command = next(cmd for cmd in record.command_records if cmd.id == FOOD_LESS)
    with pytest.raises(LocalizationError, match="terminology review"):
        localized_cue(record, command, locale, catalog=catalog, strict=True)
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="a" * 40, locale=locale)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("locale", "function"),
    [("en-US", FUNCTION), ("es-MX", FUNCTION), ("es", "OCF-FND-001"), ("pt-br", FUNCTION)],
)
def test_preview_does_not_fall_back(catalog, locale, function, monkeypatch):
    if (locale, function) == ("es", "OCF-FND-001"):
        # Exercise a deliberately missing exact draft, regardless of translation progress.
        monkeypatch.delitem(catalog.require(locale).localized_functions, function, raising=False)
    with pytest.raises(OCFError):
        preview_function(locale, function, catalog=catalog)


@pytest.mark.integration
def test_export_cli_is_explicit_and_emits_only_the_preview_schema(capsys):
    assert main(["es", FUNCTION]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "ocf-function-text-preview/v1"
    assert out["locale"] == "es" and out["function_id"] == FUNCTION
