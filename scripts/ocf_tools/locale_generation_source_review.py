"""Validate a proposed generation's source receipts, not publisher authority.

Callers must independently supply bytes, stable identity inventories and exact
revision receipts from the component-specific source validators. This module
checks their coherence; it does not validate linguistic content, supply trust,
authorize recordings, or produce an App-admissible publication descriptor.
"""

from __future__ import annotations

import hashlib
import json
import re

from .utils import OCFError

LOCALES = ("en-US", "es", "pt-BR")
COMPONENTS = {
    "functionPack": ("function", "command", "sharedBlock"),
    "guides": ("function",),
    "preparation": ("preparation",),
    "affirmations": ("affirmation",),
    "historical": ("historical",),
}
COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
IDENTITY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}")
MAX_COMPONENT_BYTES = 16 * 1024 * 1024


def _require(condition, message):
    if not condition:
        raise OCFError(message)


def _keys(value, expected, label):
    _require(isinstance(value, dict) and set(value) == set(expected), f"{label}: fields differ")


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _inventory(value, expected, label):
    _keys(value, expected, label)
    for kind, ids in value.items():
        _require(
            isinstance(ids, list)
            and bool(ids)
            and all(isinstance(identity, str) and IDENTITY.fullmatch(identity) for identity in ids)
            and ids == sorted(set(ids)),
            f"{label}: invalid or duplicate {kind} identities",
        )


def validate_source_generation(
    proposal, *, component_receipts, component_bytes, expected_identities, english_sha256
):
    """Return a non-admissible receipt only when every component matches.

    A component receipt is independently established by its source validator;
    it contains the byte hash, byte count, exact source generation/revisions,
    and sorted stable identity inventories for that component. The proposal
    merely names those receipts. It cannot confer authority on itself.

    The pinned English digests are supplied separately, not taken from the
    proposal. This source-only contract requires exact current English bytes;
    additive English evolution needs a separately verified baseline policy.
    """
    _keys(
        proposal,
        ("schema", "sequence", "coreRevision", "audioRevision", "locales"),
        "proposal",
    )
    _require(proposal["schema"] == "ocf-locale-generation-source-review/v1", "wrong schema")
    sequence = proposal["sequence"]
    core = proposal["coreRevision"]
    audio = proposal["audioRevision"]
    _require(type(sequence) is int and 1 <= sequence <= 9_999_999_999, "invalid sequence")
    _require(isinstance(core, str) and COMMIT.fullmatch(core), "invalid Core revision")
    _require(isinstance(audio, str) and COMMIT.fullmatch(audio), "invalid Audio revision")
    for label, values in (
        ("proposal locales", proposal["locales"]),
        ("component receipts", component_receipts),
        ("component bytes", component_bytes),
    ):
        _keys(values, LOCALES, label)
    _inventory(
        expected_identities,
        {kind for kinds in COMPONENTS.values() for kind in kinds},
        "canonical identities",
    )
    _keys(english_sha256, COMPONENTS, "English pins")
    for locale in LOCALES:
        for label, values in (
            ("proposal", proposal["locales"]),
            ("receipt", component_receipts),
            ("bytes", component_bytes),
        ):
            _keys(values[locale], COMPONENTS, f"{locale} {label}")
        for kind, identity_kinds in COMPONENTS.items():
            label = f"{locale}/{kind}"
            proposed = proposal["locales"][locale][kind]
            receipt = component_receipts[locale][kind]
            content = component_bytes[locale][kind]
            _keys(
                receipt,
                (
                    "kind",
                    "locale",
                    "sequence",
                    "coreRevision",
                    "audioRevision",
                    "sha256",
                    "bytes",
                    "identities",
                ),
                label,
            )
            _require(proposed == receipt, f"{label}: independently supplied receipt differs")
            _require(
                receipt["kind"] == kind
                and receipt["locale"] == locale
                and type(receipt["sequence"]) is int
                and receipt["sequence"] == sequence
                and receipt["coreRevision"] == core
                and receipt["audioRevision"] == audio,
                f"{label}: mixed generation or revision",
            )
            digest = receipt["sha256"]
            byte_limit = 8 * 1024 * 1024 if kind == "functionPack" else MAX_COMPONENT_BYTES
            _require(
                isinstance(content, bytes)
                and 0 < len(content) <= byte_limit
                and type(receipt["bytes"]) is int
                and receipt["bytes"] == len(content)
                and isinstance(digest, str)
                and SHA256.fullmatch(digest)
                and _digest(content) == digest,
                f"{label}: component bytes differ",
            )
            _inventory(receipt["identities"], identity_kinds, label)
            _require(
                receipt["identities"]
                == {name: expected_identities[name] for name in identity_kinds},
                f"{label}: canonical stable identities differ",
            )
            if locale == "en-US":
                _require(digest == english_sha256[kind], f"{label}: English pin differs")
    return {
        "schema": "ocf-locale-generation-source-receipt/v1",
        "sequence": sequence,
        "coreRevision": core,
        "audioRevision": audio,
        "componentsVerified": len(LOCALES) * len(COMPONENTS),
        "productionAuthorized": False,
        "publicationDescriptorAdmitted": False,
        "recordingReceiptVerified": False,
        "authoredTimingVerified": False,
    }


def _json(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def _stable_ids(rows, member, label):
    _require(isinstance(rows, list) and bool(rows), f"{label}: missing inventory")
    ids = [row.get(member) if isinstance(row, dict) else None for row in rows]
    _require(
        all(isinstance(identity, str) and IDENTITY.fullmatch(identity) for identity in ids)
        and len(set(ids)) == len(ids),
        f"{label}: invalid or duplicate identities",
    )
    return sorted(ids)


def _core_components(review):
    """Derive exact bytes and source receipts from a private Core projection.

    This is a private review serialization, not a new runtime guide schema.
    Call only with a separately verified, freshly generated Core review.
    """
    _require(
        review.get("schema") == "ocf-locale-source-review/v1"
        and review.get("productionAuthorized") is False
        and review.get("audioInventoryVerified") is False,
        "expected private Core source review without Audio claims",
    )
    sequence, core, audio = (
        review["sequence"],
        review["coreRevision"],
        review["proposedAudioRevision"],
    )
    evidence = review["sourceReviewEvidence"]
    for label, values in (
        ("candidate packs", review["candidatePacks"]),
        ("guide/event evidence", evidence["functions"]),
        ("Preparation source inventory", evidence["preparationResourceInventory"]),
    ):
        _keys(values, LOCALES, label)
    receipts, contents = {}, {}
    for locale in LOCALES:
        candidate = review["candidatePacks"][locale]
        payload = candidate["payload"]
        packed = _json(payload)
        _require(
            candidate["bytes"] == len(packed) and candidate["sha256"] == _digest(packed),
            f"{locale}: candidate digest or length differs",
        )
        _require(
            payload["locale"] == locale
            and payload["sequence"] == sequence
            and payload["coreRevision"] == core
            and payload["audioRevision"] == audio
            and payload["schema"] == 1
            and payload["minReader"] == 1,
            f"{locale}: candidate generation differs",
        )
        functions = payload["functions"]
        function_ids = _stable_ids(functions, "id", locale + " functions")
        commands = [command for row in functions for command in row["commands"]]
        command_ids = _stable_ids(commands, "id", locale + " commands")
        shared_ids = _stable_ids(payload["sharedBlocks"], "id", locale + " shared blocks")
        shared = {row["id"]: row["text"] for row in payload["sharedBlocks"]}
        guides = evidence["functions"][locale]
        _require(
            [row["functionId"] for row in guides] == [row["id"] for row in functions],
            f"{locale}: guide/event identity or order differs",
        )
        for function, row in zip(functions, guides, strict=True):
            _require(not function["audio"], f"{locale}: unverified recording claim")
            paragraphs = function["transcript"]
            _require(
                [item["ordinal"] for item in paragraphs] == list(range(len(paragraphs)))
                and all(
                    item["sharedBlock"] is None
                    and isinstance(item["text"], str)
                    or item["sharedBlock"] in shared
                    and item["text"] is None
                    for item in paragraphs
                ),
                f"{locale}: unresolved or reordered transcript reference",
            )
            transcript = [
                shared[event["sharedBlock"]] if event["sharedBlock"] is not None else event["text"]
                for event in paragraphs
            ]
            _require(
                transcript == [event["text"] for event in row["orderedEvents"]]
                and isinstance(row["guide"], dict)
                and bool(row["guide"]),
                f"{locale}: guide or exact event text differs",
            )
        prep = evidence["preparationResourceInventory"][locale]
        prep_ids = _stable_ids(
            [{"id": row["file"] + "/" + item["key"]} for row in prep for item in row["entries"]],
            "id",
            locale + " Preparation source keys",
        )
        data = {
            "functionPack": (
                packed,
                {"function": function_ids, "command": command_ids, "sharedBlock": shared_ids},
            ),
            "guides": (_json(guides), {"function": function_ids}),
            "preparation": (_json(prep), {"preparation": prep_ids}),
        }
        receipts[locale] = {}
        contents[locale] = {}
        for kind, (raw, identities) in data.items():
            receipts[locale][kind] = {
                "kind": kind,
                "locale": locale,
                "sequence": sequence,
                "coreRevision": core,
                "audioRevision": audio,
                "sha256": _digest(raw),
                "bytes": len(raw),
                "identities": identities,
            }
            contents[locale][kind] = raw
    return receipts, contents


def review_core_audio_generation(
    core_review, *, audio_receipts, audio_bytes, expected_identities, english_sha256
):
    """Join private Core projection and independently validated Audio components.

    English hashes and stable inventories must be established out of band;
    never derive them from the candidate accepted here. Preparation is still
    raw source metadata, not a resolved recorder schedule. The return value
    is a non-admissible private receipt, not a publishable descriptor.
    """
    receipts, contents = _core_components(core_review)
    for label, values in (("Audio receipts", audio_receipts), ("Audio bytes", audio_bytes)):
        _keys(values, LOCALES, label)
        for locale in LOCALES:
            _keys(values[locale], ("affirmations", "historical"), f"{locale} {label}")
    for locale in LOCALES:
        receipts[locale].update(audio_receipts[locale])
        contents[locale].update(audio_bytes[locale])
    proposal = {
        "schema": "ocf-locale-generation-source-review/v1",
        "sequence": core_review["sequence"],
        "coreRevision": core_review["coreRevision"],
        "audioRevision": core_review["proposedAudioRevision"],
        "locales": receipts,
    }
    return validate_source_generation(
        proposal,
        component_receipts=receipts,
        component_bytes=contents,
        expected_identities=expected_identities,
        english_sha256=english_sha256,
    )
