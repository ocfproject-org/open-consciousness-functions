"""The exact Spanish Sleep Easy draft uses its own cue and no English audio."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog

_OWNER = "OCF-SLP-005"
_PRIMARY = "Activa el sueño sereno"


def test_spanish_sleep_easy_covers_every_field_and_keeps_english_recording_unlinked():
    catalog = LocaleCatalog()
    source = catalog.require("en-US").localized_functions[_OWNER]
    pack = catalog.require("es")
    draft = pack.localized_functions[_OWNER]
    assert structural_contract(draft) == structural_contract(source)
    assert completeness(draft, source) == {"status": "needs-review", "missing": []}
    preview = preview_function("es", _OWNER, catalog=catalog)
    assert preview["guide"]["title"] == "Dormir con facilidad"
    _, body, closer = preview["script_sections"]
    assert body["text"].count(_PRIMARY) == 2
    assert closer["text"].count(_PRIMARY) == 1
    assert "Activa la calma y el sueño" not in body["text"]
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    with pytest.raises(CueTemplateError, match="terminology review"):
        expand(pack.get(body["key"]), "es", catalog)
