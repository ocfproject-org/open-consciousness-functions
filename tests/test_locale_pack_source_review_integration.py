"""Exercise the real whole-catalog projection, not a published generation."""

import hashlib
import json
import os
import subprocess
import sys

import pytest
import yaml
from ocf_tools import locale_pack_source_review as review
from ocf_tools.paths import REPO_ROOT

pytestmark = pytest.mark.integration


def test_full_canonical_source_review_preserves_real_catalog_and_receipts(tmp_path):
    commit = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    # Test workers can legitimately create files in the shared CI checkout.
    # Exercise the real clean-checkout enforcement in an independent exact
    # checkout instead of trusting or modifying that shared working tree.
    checkout = tmp_path / "source"
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    subprocess.run(
        [
            "git",
            "clone",
            "--shared",
            "--no-checkout",
            "--config",
            "core.autocrlf=false",
            "--config",
            "core.longpaths=true",
            str(REPO_ROOT),
            str(checkout),
        ],
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(checkout), "checkout", "--detach", commit], env=env, check=True
    )
    assert not subprocess.check_output(
        ["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=all"],
        text=True,
        env=env,
    ).strip()

    # Run the actual CLI in a separate process with all data-root paths bound
    # to the isolated checkout. Use the unchanged installed/test code from
    # the current scripts tree to retain the ordinary subprocess coverage.
    subprocess.run(
        ["git", "-C", str(REPO_ROOT), "diff", "--quiet", commit, "--", "scripts"],
        check=True,
    )
    env.update(
        OCF_DATA_ROOT=str(checkout),
        OCF_WORK_DIR=str(tmp_path / "work"),
        PYTHONPATH=str(REPO_ROOT / "scripts"),
        PYTHONDONTWRITEBYTECODE="1",
    )
    output = tmp_path / "review.json"
    # Audio is not available in the Core checkout: the revision here is a
    # synthetic proposal identity, never Audio proof or a publisher marker.
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ocf_tools.locale_pack_source_review",
            "--source-commit",
            commit,
            "--audio-revision",
            "b" * 40,
            "--sequence",
            "1",
            "--output",
            str(output),
        ],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )
    envelope = json.loads(output.read_bytes())
    assert not subprocess.check_output(
        ["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=all"],
        text=True,
        env=env,
    ).strip()
    assert envelope["coreRevision"] == commit
    assert not envelope["productionAuthorized"]
    assert not envelope["audioInventoryVerified"]
    assert tuple(envelope["candidatePacks"]) == review.LOCALES
    canonical_locale = checkout / "locales/en-US"
    manifest = yaml.safe_load((canonical_locale / "manifest.yaml").read_bytes())
    canonical = sorted(
        yaml.safe_load((canonical_locale / row["file"]).read_bytes())["function_id"]
        for row in manifest["resources"]
        if row["domain"] == "function"
    )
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
            (row["id"], [item["id"] for item in row["commands"]]) for row in payload["functions"]
        ]
        if stable is None:
            stable = ids
        assert stable == ids
