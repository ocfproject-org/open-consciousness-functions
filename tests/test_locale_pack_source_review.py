"""Exact canonical projection proof, not a runtime publisher test."""

import copy
import hashlib

import pytest
from ocf_tools import locale_pack_source_review as review
from ocf_tools.locale import LocaleCatalog
from ocf_tools.locale_generation_source_review import _core_components, review_core_audio_generation
from ocf_tools.utils import OCFError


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
            projected["blocks"][item["sharedBlock"]][2] if item["sharedBlock"] else item["text"]
            for item in row["transcript"]
        ]
        assert text == [event["text"] for event in projected["evidence"]["orderedEvents"]]
        assert projected["evidence"]["template"]["id"] == review._NATIVE_TEMPLATE
        assert projected["blocks"]
        if locale != "en-US":
            assert projected["evidence"]["guide"]["commands"][0]["steps"]
            assert projected["evidence"]["source"]["function"]["sha256"]
    _assert_coherent_private_join(value)


def test_preparation_resource_inventory_exact_locale_structure():
    value = review._preparation_inventory()
    assert tuple(value) == review.LOCALES
    for locale, files in value.items():
        assert [row["file"] for row in files] == list(review.PREPARATION_FILES)
        assert all(len(row["sha256"]) == 64 for row in files)
        assert all(row["entries"] for row in files)
        assert any(entry["variables"] for row in files for entry in row["entries"])
        if locale != "en-US":
            assert all(entry["status"] == "draft" for row in files for entry in row["entries"])


def _assert_coherent_private_join(projection):
    # The fixture contains real Core function and Preparation source text,
    # but deliberately synthetic independently supplied Audio test receipts.
    core_revision, audio_revision = "a" * 40, "b" * 40
    preparation = review._preparation_inventory()
    source = {
        "schema": "ocf-locale-source-review/v1",
        "productionAuthorized": False,
        "audioInventoryVerified": False,
        "coreRevision": core_revision,
        "proposedAudioRevision": audio_revision,
        "sequence": 2,
        "candidatePacks": {},
        "sourceReviewEvidence": {
            "functions": {},
            "preparationResourceInventory": preparation,
        },
    }
    for locale, row in projection.items():
        payload = {
            "schema": 1,
            "minReader": 1,
            "sequence": 2,
            "locale": locale,
            "coreRevision": core_revision,
            "audioRevision": audio_revision,
            "functions": [row["function"]],
            "sharedBlocks": [
                {"id": key, "text": value[2]} for key, value in sorted(row["blocks"].items())
            ],
        }
        raw = review._json(payload)
        source["candidatePacks"][locale] = {
            "payload": payload,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        source["sourceReviewEvidence"]["functions"][locale] = [row["evidence"]]

    english = projection["en-US"]
    identities = {
        "function": ["OCF-BOD-010"],
        "command": sorted(row["id"] for row in english["function"]["commands"]),
        "sharedBlock": sorted(english["blocks"]),
        "preparation": sorted(
            row["file"] + "/" + item["key"]
            for row in preparation["en-US"]
            for item in row["entries"]
        ),
        "affirmation": ["fixture-af"],
        "historical": ["fixture-h"],
    }

    # Establish fixture pins from separately serialized expected projections;
    # the join receives the pins as inputs, never substitutes candidate hashes.
    english_bytes = {
        "functionPack": review._json(source["candidatePacks"]["en-US"]["payload"]),
        "guides": review._json([english["evidence"]]),
        "preparation": review._json(preparation["en-US"]),
    }
    audio_receipts, audio_bytes = {}, {}
    for locale in review.LOCALES:
        audio_receipts[locale], audio_bytes[locale] = {}, {}
        for kind, id_kind in (("affirmations", "affirmation"), ("historical", "historical")):
            raw = f"synthetic Audio {locale}/{kind}".encode()
            audio_bytes[locale][kind] = raw
            audio_receipts[locale][kind] = {
                "kind": kind,
                "locale": locale,
                "sequence": 2,
                "coreRevision": core_revision,
                "audioRevision": audio_revision,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "identities": {id_kind: identities[id_kind]},
            }
            if locale == "en-US":
                english_bytes[kind] = raw
    inputs = {
        "audio_receipts": audio_receipts,
        "audio_bytes": audio_bytes,
        "expected_identities": identities,
        "english_sha256": {
            kind: hashlib.sha256(raw).hexdigest() for kind, raw in english_bytes.items()
        },
    }
    receipt = review_core_audio_generation(source, **inputs)
    assert receipt["componentsVerified"] == 15
    assert not any(
        receipt[key]
        for key in (
            "productionAuthorized",
            "publicationDescriptorAdmitted",
            "recordingReceiptVerified",
            "authoredTimingVerified",
        )
    )
    assert _core_components(source)[1]["en-US"] == {
        key: english_bytes[key] for key in ("functionPack", "guides", "preparation")
    }
    changed = copy.deepcopy(source)
    changed["sourceReviewEvidence"]["functions"]["es"][0]["orderedEvents"][0]["text"] += "!"
    with pytest.raises(OCFError, match="exact event text differs"):
        review_core_audio_generation(changed, **inputs)

    changed = copy.deepcopy(source)
    changed["candidatePacks"]["pt-BR"]["payload"]["functions"][0]["audio"] = ["invented"]
    packed = review._json(changed["candidatePacks"]["pt-BR"]["payload"])
    changed["candidatePacks"]["pt-BR"].update(
        bytes=len(packed), sha256=hashlib.sha256(packed).hexdigest()
    )
    with pytest.raises(OCFError, match="unverified recording claim"):
        review_core_audio_generation(changed, **inputs)

    tampered = copy.deepcopy(inputs)
    tampered["audio_receipts"]["pt-BR"]["historical"]["audioRevision"] = "c" * 40
    with pytest.raises(OCFError, match="mixed generation or revision"):
        review_core_audio_generation(source, **tampered)
    for kind in inputs["english_sha256"]:
        tampered = copy.deepcopy(inputs)
        tampered["english_sha256"][kind] = "0" * 64
        with pytest.raises(OCFError, match="English pin differs"):
            review_core_audio_generation(source, **tampered)


@pytest.mark.parametrize("value", ["", "x" * 257, "hidden\x00", "😀" * 129])
def test_v1_text_reader_bounds_reject_invalid_values(value):
    with pytest.raises(OCFError, match="reader constraints"):
        review._text(value, 256)


def test_projection_inventory_rejects_missing_plan(monkeypatch):
    def missing(*args, **kwargs):
        raise OCFError("unavailable canonical plan")

    monkeypatch.setattr(review, "build_complete_session_plan", missing)
    with pytest.raises(OCFError, match="unavailable canonical plan"):
        review._plan_inventory(["OCF-BOD-010"])


@pytest.mark.parametrize("revision", ["main", "a" * 39])
def test_revision_requires_full_commit(revision):
    with pytest.raises(OCFError, match="exact Core revision"):
        review._require_revision(revision)
