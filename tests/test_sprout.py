"""Verify Sprout's single-source cue, use order and standard session schedule."""

import pytest
from ocf_tools.locale import LocaleCatalog

pytestmark = pytest.mark.integration


def test_sprout_has_one_canonical_command_and_no_added_narration():
    catalog = LocaleCatalog()
    pack = catalog.require("en-US")
    source = pack.localized_functions["OCF-BOD-016"]
    activation = source["activation"]
    assert activation["command_id"] == "OCF-CMD-BOD-016-PRIMARY"
    assert activation["display_cue"]["text"] == "PLUS-SPROUT"
    spoken = activation["spoken_cue"]["text"]
    assert spoken == "Plus Sprout"
    assert source["secondary_commands"] == []
    assert spoken.casefold() not in source["description"]["text"].casefold()
    assert [step["operation"] for step in activation["procedure_steps"]] == [
        "select-target-area",
        "think-or-say-command",
        "represent-result",
    ]
    sequence = source["narration"]["sequence"]
    assert [(row["role"], row["repetitions"]) for row in sequence] == [
        ("opener", 1),
        ("function-body", 4),
        ("closer", 1),
    ]
    assert set(source["entries"]) == {row["key"] for row in sequence}
    for row, expected_occurrences in zip(sequence, (0, 2, 1), strict=True):
        key = row["key"]
        raw = source["entries"][key]["text"]
        assert spoken not in raw
        assert raw.count("{{ cue.primary }}") == expected_occurrences
        resolved, origin = catalog.resource(key, "en-US", domain="narration", fallback=False)
        assert resolved.text == raw.replace("{{ cue.primary }}", spoken)
        assert origin.origin_locale == "en-US"
