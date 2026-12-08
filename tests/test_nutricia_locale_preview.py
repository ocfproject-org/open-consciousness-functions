"""Nutricia previews preserve mode identity without certifying translated audio."""

import pytest
from ocf_tools.commands import localized_cue
from ocf_tools.cue_templates import expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.indexes import load_function_by_id
from ocf_tools.locale import LocaleCatalog, LocalizationError
from ocf_tools.public_site_export import export_data
from ocf_tools.utils import OCFError

ID = "OCF-BOD-010"
FOOD_LESS = "OCF-CMD-BOD-010-FOOD-LESS"


@pytest.mark.integration
@pytest.mark.parametrize(
    ("locale", "spoken"),
    [("es", "Activa el modo de menor retención"), ("pt-BR", "Ative o modo de menor retenção")],
)
def test_nutricia_preview_preserves_modes_symbols_and_review_gate(locale, spoken):
    catalog = LocaleCatalog()
    assert not catalog.problems
    canonical = catalog.require("en-US").localized_functions[ID]
    pack = catalog.require(locale)
    translated = pack.localized_functions[ID]
    assert pack.status == "machine"
    assert structural_contract(canonical) == structural_contract(translated)
    assert completeness(translated, canonical) == {"status": "needs-review", "missing": []}
    assert translated["audio"]["script_status"] == "draft"
    assert [item["command_id"] for item in translated["secondary_commands"]] == [FOOD_LESS]
    assert translated["secondary_commands"][0]["spoken_cue"]["text"] == spoken
    primary = translated["activation"]["spoken_cue"]["text"]
    assert primary != spoken and primary.split()[0] == spoken.split()[0]
    assert translated["activation"]["display_cue"]["text"] == primary.upper()
    for key, entry in translated["entries"].items():
        assert entry["status"] == "draft"
        assert entry["text"] != canonical["entries"][key]["text"]
        assert entry.get("cue_template") == canonical["entries"][key].get("cue_template")

    resource = pack.get("hplus.function.ocf-bod-010.function-body")
    text, references = expand(resource, locale, catalog, draft_review=True)
    assert spoken in text and primary in text
    assert "Plus Food Less" not in text
    assert {ref["provenance"]["command_id"] for ref in references} == {
        FOOD_LESS,
        "OCF-CMD-BOD-010-PRIMARY",
    }
    assert all(not ref["provenance"]["production_authorized"] for ref in references)
    assert "{{" not in text

    record = load_function_by_id(ID)
    command = next(command for command in record.command_records if command.id == FOOD_LESS)
    preview = localized_cue(record, command, locale, catalog=catalog)
    assert preview["display_locale"] == locale and preview["display_cue"] == spoken.upper()
    assert preview["spoken_cue"] is None
    assert preview["binding_status"] == "requires-locale-review"
    with pytest.raises(LocalizationError, match="terminology review"):
        localized_cue(record, command, locale, catalog=catalog, strict=True)
    english = localized_cue(record, command, "en-US", catalog=catalog, strict=True)
    assert english["spoken_cue"] == "Plus Food Less"
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="a" * 40, locale=locale)
