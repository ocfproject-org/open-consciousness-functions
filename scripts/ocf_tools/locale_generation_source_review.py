"""Validate a proposed generation's source receipts, not publisher authority.

Callers must independently supply bytes, stable identity inventories and exact
revision receipts from the component-specific source validators. This module
checks their coherence; it does not validate linguistic content, supply trust,
authorize recordings, or produce an App-admissible publication descriptor.
"""

from __future__ import annotations

import hashlib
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
                receipt["identities"] == {name: expected_identities[name] for name in identity_kinds},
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
