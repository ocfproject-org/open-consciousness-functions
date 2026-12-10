"""Draft Empathize narration uses only its exact Spanish activation cue."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog


def test_spanish_empathize_complete_and_not_approved_for_production():
    owner = "OCF-EMO-003"
    phrase = "Activa la conexión empática"
    catalog = LocaleCatalog()
    pack = catalog.require("es")
    draft = pack.localized_functions[owner]
    source = catalog.require("en-US").localized_functions[owner]
    assert structural_contract(draft) == structural_contract(source)
    assert completeness(draft, source) == {"status": "needs-review", "missing": []}
    preview = preview_function("es", owner, catalog=catalog)
    assert preview["guide"]["title"] == "Conectar con empatía"
    command = preview["guide"]["commands"][0]
    assert (command["id"], command["spoken_cue"]) == ("OCF-CMD-EMO-003-PRIMARY", phrase)
    opener, body, closer = preview["script_sections"]
    assert "Plus Empathize" not in "\n".join(item["text"] for item in (opener, body, closer))
    assert [section["role"] for section in (opener, body, closer)] == [
        "opener",
        "function-body",
        "closer",
    ]
    assert (
        opener["text"].count(phrase),
        body["text"].count(phrase),
        closer["text"].count(phrase),
    ) == (0, 2, 1)
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    with pytest.raises(CueTemplateError, match="terminology review"):
        expand(pack.get(body["key"]), "es", catalog)
