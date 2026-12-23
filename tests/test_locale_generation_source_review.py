"""Source-only descriptor coherence; synthetic inputs do not imply admission."""

import copy
import hashlib

import pytest

from ocf_tools.locale_generation_source_review import (
    COMPONENTS,
    LOCALES,
    validate_source_generation,
)
from ocf_tools.utils import OCFError


def fixture():
    core = "a" * 40
    audio = "b" * 40
    ids = {
        kind: [kind + "-one", kind + "-two"] for kinds in COMPONENTS.values() for kind in kinds
    }
    receipts = {}
    contents = {}
    for locale in LOCALES:
        receipts[locale] = {}
        contents[locale] = {}
        for kind, names in COMPONENTS.items():
            data = f"synthetic {locale} {kind}".encode()
            contents[locale][kind] = data
            receipts[locale][kind] = {
                "kind": kind,
                "locale": locale,
                "sequence": 2,
                "coreRevision": core,
                "audioRevision": audio,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "identities": {name: ids[name][:] for name in names},
            }
    proposal = {
        "schema": "ocf-locale-generation-source-review/v1",
        "sequence": 2,
        "coreRevision": core,
        "audioRevision": audio,
        "locales": copy.deepcopy(receipts),
    }
    return proposal, {
        "component_receipts": receipts,
        "component_bytes": contents,
        "expected_identities": ids,
        "english_sha256": {kind: row["sha256"] for kind, row in receipts["en-US"].items()},
    }


def test_coherent_receipts_do_not_grant_publication():
    proposal, inputs = fixture()
    assert validate_source_generation(proposal, **inputs) == {
        "schema": "ocf-locale-generation-source-receipt/v1",
        "sequence": 2,
        "coreRevision": "a" * 40,
        "audioRevision": "b" * 40,
        "componentsVerified": 15,
        "productionAuthorized": False,
        "publicationDescriptorAdmitted": False,
        "recordingReceiptVerified": False,
        "authoredTimingVerified": False,
    }


@pytest.mark.parametrize("locale", LOCALES)
@pytest.mark.parametrize("kind", COMPONENTS)
def test_all_components_required(locale, kind):
    proposal, inputs = fixture()
    del proposal["locales"][locale][kind]
    with pytest.raises(OCFError, match="fields differ"):
        validate_source_generation(proposal, **inputs)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sequence", 3),
        ("coreRevision", "c" * 40),
        ("audioRevision", "c" * 40),
        ("locale", "es"),
        ("kind", "guides"),
    ],
)
def test_mixed_generation_fails_even_when_proposal_agrees(field, value):
    proposal, inputs = fixture()
    receipt = inputs["component_receipts"]["pt-BR"]["affirmations"]
    receipt[field] = value
    proposal["locales"]["pt-BR"]["affirmations"] = copy.deepcopy(receipt)
    with pytest.raises(OCFError, match="mixed generation or revision"):
        validate_source_generation(proposal, **inputs)


def test_proposal_cannot_override_independent_receipt():
    proposal, inputs = fixture()
    proposal["locales"]["es"]["guides"]["sha256"] = "c" * 64
    with pytest.raises(OCFError, match="independently supplied receipt differs"):
        validate_source_generation(proposal, **inputs)


def test_modified_bytes_rejected():
    proposal, inputs = fixture()
    inputs["component_bytes"]["es"]["guides"] += b"!"
    with pytest.raises(OCFError, match="component bytes differ"):
        validate_source_generation(proposal, **inputs)


@pytest.mark.parametrize("ids", [["function-one"], ["function-one", "function-one"]])
def test_missing_or_duplicate_stable_ids_rejected(ids):
    proposal, inputs = fixture()
    receipt = inputs["component_receipts"]["es"]["guides"]
    receipt["identities"]["function"] = ids
    proposal["locales"]["es"]["guides"] = copy.deepcopy(receipt)
    with pytest.raises(OCFError, match="identities"):
        validate_source_generation(proposal, **inputs)


def test_rehashed_english_bytes_still_rejected():
    proposal, inputs = fixture()
    content = b"new English text"
    inputs["component_bytes"]["en-US"]["historical"] = content
    receipt = inputs["component_receipts"]["en-US"]["historical"]
    receipt.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
    proposal["locales"]["en-US"]["historical"] = copy.deepcopy(receipt)
    with pytest.raises(OCFError, match="English pin differs"):
        validate_source_generation(proposal, **inputs)
