"""Sprout's additive source draft must not rewrite approved English or cue structure."""

import hashlib

import pytest
from ocf_tools.function_catalog import structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog

pytestmark = pytest.mark.unit

_FUNCTION = "OCF-BOD-016"
_COMMAND = "OCF-CMD-BOD-016-PRIMARY"
_ENGLISH_HASHES = (
    "f8c5af08c96b0c3bbcaa01a8c65c1c90b81bb035e9b822defd39e1639b89aae9",
    "b90a593e8a881b24187435b881ca8fc4f4dfccf20f710d5a6743e574d39cb987",
    "a6af69302cfee768fd2189c34feba9cb29986b479d4455bd5431f4783354c815",
)


@pytest.mark.parametrize(
    ("locale", "spoken"),
    (
        ("es", "Activa el crecimiento del pelo"),
        ("pt-BR", "Ative o crescimento dos cabelos e pelos"),
    ),
)
def test_sprout_additive_locale_draft_preserves_exact_owner_text_and_identity(locale, spoken):
    catalog = LocaleCatalog()
    canonical = catalog.require("en-US")
    localized = catalog.require(locale)
    assert canonical.localized_functions.keys() == localized.localized_functions.keys()
    english = canonical.localized_functions[_FUNCTION]
    local = localized.localized_functions[_FUNCTION]
    assert structural_contract(english) == structural_contract(local)
    assert english["activation"]["command_id"] == local["activation"]["command_id"] == _COMMAND
    assert english["activation"]["display_cue"]["text"] == "PLUS-SPROUT"
    assert english["activation"]["spoken_cue"]["text"] == "Plus Sprout"
    assert local["activation"]["display_cue"]["text"] == spoken.upper()
    assert local["activation"]["spoken_cue"]["text"] == spoken
    assert local["audio"]["script_status"] == "draft"
    assert local["audio"]["implementation_status"] == "not-started"
    assert local["localization"]["status"] == "needs-review"

    ready = preview_function(locale, _FUNCTION, catalog=catalog)
    assert ready["status"] == "provisional"
    assert ready["production_authorized"] is ready["official_audio_available"] is False
    sequence = english["narration"]["sequence"]
    assert [(row["role"], row["repetitions"]) for row in sequence] == [
        ("opener", 1),
        ("function-body", 4),
        ("closer", 1),
    ]
    assert set(local["entries"]) == set(english["entries"])
    for idx, (row, localized_section) in enumerate(
        zip(sequence, ready["script_sections"], strict=True)
    ):
        key = row["key"]
        english_narration, origin = catalog.resource(
            key, "en-US", domain="narration", fallback=False
        )
        assert origin.origin_locale == "en-US"
        assert hashlib.sha256(english_narration.text.encode()).hexdigest() == _ENGLISH_HASHES[idx]
        raw = local["entries"][key]["text"]
        assert local["entries"][key]["status"] == "draft"
        assert raw.count("{{ cue.primary }}") == (0, 2, 1)[idx]
        assert spoken not in raw
        assert localized_section["text"] == raw.replace("{{ cue.primary }}", spoken)
        assert len(localized_section["text"].split("\n\n")) == (1, 13, 5)[idx]
