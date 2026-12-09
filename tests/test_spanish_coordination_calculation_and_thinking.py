"""Spanish wellness previews retain the English IDs without borrowing English cues."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog


@pytest.mark.parametrize(
    ("owner", "title", "phrase", "english_phrase"),
    [
        ("OCF-PRF-003", "Coordinación", "Activa la coordinación", "Plus Coordinate"),
        ("OCF-COG-002", "Cálculo mental", "Activa el cálculo mental", "Plus Calculate"),
        ("OCF-COG-007", "Pensamiento ágil", "Activa el pensamiento ágil", "Plus Think"),
    ],
)
def test_complete_draft_with_its_own_cue_and_unchanged_ids(owner, title, phrase, english_phrase):
    catalog = LocaleCatalog()
    spanish = catalog.require("es")
    english = catalog.require("en-US")
    draft = spanish.localized_functions[owner]
    source = english.localized_functions[owner]
    assert structural_contract(draft) == structural_contract(source)
    assert completeness(draft, source) == {"status": "needs-review", "missing": []}
    assert source["activation"]["spoken_cue"]["text"] == english_phrase
    preview = preview_function("es", owner, catalog=catalog)
    assert preview["guide"]["title"] == title
    command = preview["guide"]["commands"][0]
    assert command["id"] == source["activation"]["command_id"]
    assert command["spoken_cue"] == phrase
    opener, body, closer = preview["script_sections"]
    assert [part["role"] for part in (opener, body, closer)] == [
        "opener",
        "function-body",
        "closer",
    ]
    assert [part["text"].count(phrase) for part in (opener, body, closer)] == [0, 1, 1]
    assert all(
        english_phrase.casefold() not in part["text"].casefold() for part in (opener, body, closer)
    )
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    with pytest.raises(CueTemplateError, match="terminology review"):
        expand(spanish.get(body["key"]), "es", catalog)
