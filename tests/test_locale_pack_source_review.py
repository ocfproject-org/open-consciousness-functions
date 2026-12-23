"""Exact canonical projection proof, not a runtime publisher test."""

from ocf_tools import locale_pack_source_review as review
from ocf_tools.locale import LocaleCatalog


def test_real_nutricia_source_projection():
    identity = "OCF-BOD-010"
    catalog = LocaleCatalog()
    # This is a private source projection, not a new public guide authority.
    # The actual canonical guide export is exercised separately by its suite.
    guide = {
        "commands": [
            {
                "command_id": row["command_id"],
                "display_cue": row["display_cue"],
            }
            for row in [
                catalog.require("en-US").localized_functions[identity]["activation"],
                *catalog.require("en-US").localized_functions[identity]["secondary_commands"],
            ]
            if row["role"] != "legacy-alias"
        ]
    }
    value = review._project_function(identity, catalog, guide)
    assert tuple(value) == review.LOCALES
    canonical = value["en-US"]["function"]
    assert canonical["title"] == "Nutricia"
    assert canonical["commands"][0]["cue"] == "PLUS-FOOD MORE"
    assert len(canonical["transcript"]) > 20
    for locale, projected in value.items():
        row = projected["function"]
        assert not row["audio"]
        assert [item["id"] for item in row["commands"]] == [
            item["id"] for item in canonical["commands"]
        ]
        text = [
            projected["blocks"][item["sharedBlock"]][2]
            if item["sharedBlock"] else item["text"]
            for item in row["transcript"]
        ]
        assert text == [event["text"] for event in projected["evidence"]["orderedEvents"]]
        assert projected["evidence"]["template"]["id"] == review._NATIVE_TEMPLATE
        assert projected["blocks"]
        if locale != "en-US":
            assert projected["evidence"]["guide"]["commands"][0]["steps"]
            assert projected["evidence"]["source"]["function"]["sha256"]


def test_preparation_resource_inventory_exact_locale_structure():
    value = review._preparation_inventory()
    assert tuple(value) == review.LOCALES
    for locale, files in value.items():
        assert [row["file"] for row in files] == list(review.PREPARATION_FILES)
        assert all(len(row["sha256"]) == 64 for row in files)
        assert all(row["entries"] for row in files)
        assert any(
            entry["variables"]
            for row in files
            for entry in row["entries"]
        )
        if locale != "en-US":
            assert all(
                entry["status"] == "draft"
                for row in files
                for entry in row["entries"]
            )
