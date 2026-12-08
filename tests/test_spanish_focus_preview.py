"""The exact Spanish Focus guide uses its full draft cue, not Focus states."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog

_IDENTITY = "OCF-FND-002"


def test_spanish_focus_guide_passes_all_function_sections_but_not_strict_speech():
    catalog = LocaleCatalog()
    preview = preview_function("es", _IDENTITY, catalog=catalog)
    assert preview["guide"]["title"] == "Concentración"
    (cue,) = preview["guide"]["commands"]
    assert cue["id"] == "OCF-CMD-FND-002-PRIMARY"
    assert cue["spoken_cue"] == "Activa la concentración"
    assert [row["role"] for row in preview["script_sections"]] == [
        "opener",
        "function-body",
        "closer",
    ]
    assert preview["script_sections"][1]["text"].count(cue["spoken_cue"]) == 2
    assert "Enfoque Diez u Once" in preview["guide"]["related_functions"][0]["text"]
    assert preview["official_audio_available"] is preview["production_authorized"] is False
    entry = catalog.require("es").get(preview["script_sections"][1]["key"])
    with pytest.raises(CueTemplateError, match="requires locale terminology review"):
        expand(entry, "es", catalog)
