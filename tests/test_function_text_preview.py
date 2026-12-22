"""Clients share canonical text without teaching or rendering an English fallback."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from ocf_tools.commands import localized_cue
from ocf_tools.cue_templates import expand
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
@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_external_title_requires_explicit_nonproduction_provenance(catalog, locale, monkeypatch):
    function = "OCF-EXP-007"
    key = "hplus.function.ocf-exp-007.guided-healing-start"
    title_key = "functions.ocf-fnd-001.title"
    pack = catalog.require(locale)
    entry = pack.entries[key]
    title = pack.entries[title_key]

    def title_reference():
        text, references = expand(entry, locale, catalog, draft_review=True)
        provenance = next(
            row["provenance"]
            for row in references
            if row["symbol"] == "function.title.OCF-FND-001"
        )
        assert provenance["external"] is True
        assert provenance["source_key"] == title_key and provenance["source_locale"] == locale
        return text, provenance

    # Canonical-authorized external wording is previewable only as an
    # explicitly non-production, same-locale draft.
    text, provenance = title_reference()
    assert provenance["production_authorized"] is False
    preview = preview_function(locale, function, catalog=catalog)
    assert preview["production_authorized"] is False
    assert next(row["text"] for row in preview["script_sections"] if row["key"] == key) == text

    # A mixed-status catalog can still resolve the correct title and words.
    # The public preview must refuse it without explicit draft authorization.
    monkeypatch.setitem(pack.localized_functions["OCF-FND-001"]["title"], "status", "reviewed")
    monkeypatch.setitem(pack.entries, title_key, replace(title, status="reviewed"))
    resolved, provenance = title_reference()
    assert resolved == text and "production_authorized" not in provenance
    with pytest.raises(OCFError, match="source-authorized exact-locale draft wording"):
        preview_function(locale, function, catalog=catalog)


@pytest.mark.integration
@pytest.mark.parametrize(
    ("locale", "function"),
    [("en-US", FUNCTION), ("es-MX", FUNCTION), ("es", "OCF-FND-001"), ("pt-br", FUNCTION)],
)
def test_preview_does_not_fall_back(catalog, locale, function, monkeypatch):
    if locale == "es":
        monkeypatch.delitem(catalog.require("es").localized_functions, function)
    with pytest.raises(OCFError):
        preview_function(locale, function, catalog=catalog)


@pytest.mark.integration
def test_export_cli_is_explicit_and_emits_only_the_preview_schema(capsys):
    assert main(["es", FUNCTION]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "ocf-function-text-preview/v1"
    assert out["locale"] == "es" and out["function_id"] == FUNCTION
