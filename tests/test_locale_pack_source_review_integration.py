"""Exercise the real whole-catalog projection, not a published generation."""

import hashlib
import subprocess

import pytest
from ocf_tools import locale_pack_source_review as review
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT

pytestmark = pytest.mark.integration


def test_full_canonical_source_review_preserves_real_catalog_and_receipts():
    commit = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    # Audio is not available in the Core checkout: the revision here is a
    # synthetic proposal identity, never Audio proof or a publisher marker.
    envelope = review.build_source_review(commit, "b" * 40, 1)
    assert envelope["coreRevision"] == commit
    assert not envelope["productionAuthorized"]
    assert not envelope["audioInventoryVerified"]
    assert tuple(envelope["candidatePacks"]) == review.LOCALES
    catalog = LocaleCatalog()
    canonical = sorted(catalog.require("en-US").localized_functions)
    assert canonical
    inventory = envelope["sourceReviewEvidence"]["canonicalPlanResourceInventory"]
    assert {identity for row in inventory for identity in row["functions"]} == set(canonical)
    stable = None
    for locale, candidate in envelope["candidatePacks"].items():
        payload = candidate["payload"]
        encoded = review._json(payload)
        assert candidate["bytes"] == len(encoded)
        assert candidate["sha256"] == hashlib.sha256(encoded).hexdigest()
        assert payload["locale"] == locale
        assert [row["id"] for row in payload["functions"]] == canonical
        assert all(not row["audio"] for row in payload["functions"])
        ids = [
            (row["id"], [item["id"] for item in row["commands"]])
            for row in payload["functions"]
        ]
        if stable is None:
            stable = ids
        assert stable == ids
