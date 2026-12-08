"""Speak Up binds exact draft text without turning it into reviewed speech."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog

_OWNER = "OCF-COM-001"
_PRIMARY = "Activa tu voz clara"


def test_spanish_speak_up_includes_the_complete_guide_and_three_script_sections():
    catalog = LocaleCatalog()
    source = catalog.require("en-US").localized_functions[_OWNER]
    pack = catalog.require("es")
    draft = pack.localized_functions[_OWNER]
    assert structural_contract(draft) == structural_contract(source)
    assert completeness(draft, source) == {"status": "needs-review", "missing": []}
    preview = preview_function("es", _OWNER, catalog=catalog)
    assert preview["guide"]["title"] == "Hablar con claridad"
    command = preview["guide"]["commands"][0]
    assert command["id"] == "OCF-CMD-COM-001-PRIMARY"
    assert command["spoken_cue"] == _PRIMARY
    opener, body, closer = preview["script_sections"]
    assert [row["role"] for row in (opener, body, closer)] == ["opener", "function-body", "closer"]
    assert _PRIMARY not in opener["text"]
    assert body["text"].count(_PRIMARY) == closer["text"].count(_PRIMARY) == 1
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    with pytest.raises(CueTemplateError, match="terminology review"):
        expand(pack.get(body["key"]), "es", catalog)
