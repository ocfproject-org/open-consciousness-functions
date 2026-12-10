"""The exact Spanish Focus guide uses its full draft cue, not Focus states."""

from dataclasses import replace

import pytest
from ocf_tools.commands import CommandMetadataError, localized_cue
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_text_preview import preview_function
from ocf_tools.indexes import load_function_by_id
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


@pytest.mark.parametrize("kind", ["display", "spoken"])
def test_spanish_focus_authority_rejects_a_disagreeing_legacy_alias(kind, monkeypatch):
    catalog = LocaleCatalog()
    owner = load_function_by_id(_IDENTITY)
    assert owner is not None
    command = next(
        command for command in owner.command_records if command.id == "OCF-CMD-FND-002-PRIMARY"
    )
    key = f"commands.{command.id.lower()}.{kind}-cue"
    entries = catalog.require("es").entries
    monkeypatch.setitem(entries, key, replace(entries[key], text="Wrong synthetic alias"))
    with pytest.raises(CommandMetadataError, match=f"{kind} alias conflicts"):
        localized_cue(owner, command, "es", catalog=catalog)
