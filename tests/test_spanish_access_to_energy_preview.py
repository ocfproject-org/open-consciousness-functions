"""Spanish Access to Energy keeps both canonical command identities."""

import pytest
from ocf_tools.commands import localized_cue
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.indexes import load_function_by_id
from ocf_tools.locale import LocaleCatalog, LocalizationError

_OWNER = "OCF-FND-001"
_PRIMARY = "OCF-CMD-FND-001-PRIMARY"
_LEGACY_CLOSE = "OCF-CMD-FND-001-ACCESS-CLOSE"


def test_spanish_energy_preview_keeps_legacy_close_independent_and_blocks_strict_speech():
    catalog = LocaleCatalog()
    canonical = catalog.require("en-US").localized_functions[_OWNER]
    spanish_pack = catalog.require("es")
    draft = spanish_pack.localized_functions[_OWNER]
    assert structural_contract(draft) == structural_contract(canonical)
    assert completeness(draft, canonical) == {"status": "needs-review", "missing": []}
    preview = preview_function("es", _OWNER, catalog=catalog)
    assert preview["guide"]["title"] == "Acceso a la energía"
    guide_cues = {cue["id"]: cue["spoken_cue"] for cue in preview["guide"]["commands"]}
    assert guide_cues == {
        _PRIMARY: "Activa tu energía",
        _LEGACY_CLOSE: "Activa el cierre del canal de acceso",
    }
    opener, body, closer = preview["script_sections"]
    assert [row["role"] for row in (opener, body, closer)] == ["opener", "function-body", "closer"]
    assert body["text"].count(guide_cues[_PRIMARY]) == 2
    assert closer["text"].count(guide_cues[_PRIMARY]) == 1
    assert guide_cues[_LEGACY_CLOSE] not in body["text"]
    legacy_narration = spanish_pack.get("hplus.function.ocf-fnd-001.access-close")
    assert guide_cues[_LEGACY_CLOSE] in legacy_narration.text
    assert legacy_narration.status == "draft"
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    with pytest.raises(CueTemplateError, match="terminology review"):
        expand(spanish_pack.get(body["key"]), "es", catalog)
    owner = load_function_by_id(_OWNER)
    legacy = next(command for command in owner.command_records if command.id == _LEGACY_CLOSE)
    with pytest.raises(LocalizationError, match="terminology review"):
        localized_cue(owner, legacy, "es", catalog=catalog, strict=True)
