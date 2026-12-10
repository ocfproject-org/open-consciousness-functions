"""Verify the entirely authored Spanish shared v3 resource stays preview only."""

import re
from copy import deepcopy

import yaml
from ocf_tools.locale_session_worklist import narration_draft, worklist
from ocf_tools.paths import REPO_ROOT

_NAME = "shared-session-003.yaml"
_REVISION = "OCF-SHARED-SESSION-003"


def test_spanish_v3_preserves_all_shared_sections_cue_identities_and_counts():
    locales = REPO_ROOT / "locales"
    spanish = locales / "es"
    draft = yaml.safe_load((spanish / _NAME).read_bytes())
    assert not any(
        row["file"] == _NAME
        for row in yaml.safe_load((spanish / "manifest.yaml").read_bytes())["resources"]
    )
    expected = worklist(REPO_ROOT, "es")
    returned = deepcopy(expected)
    (batch,) = [b for b in returned["batches"] if (b["file"], b["revision"]) == (_NAME, _REVISION)]
    entries = draft["entries"]
    assert list(entries) == [unit["path"][1] for unit in batch["units"]]
    assert len(entries) == 24
    for unit in batch["units"]:
        unit["translation"] = entries[unit["path"][1]]["text"]
    assert {u["shared_cue_id"] for u in batch["units"] if u.get("shared_cue_id")} == {
        "OCF-SHARED-CUE-ACCESS-OPEN",
        "OCF-SHARED-CUE-ACCESS-CLOSE",
    }
    rebuilt = narration_draft(REPO_ROOT, expected, returned, _NAME, _REVISION)
    for row in rebuilt["entries"].values():
        row.pop("notes", None)
    assert rebuilt == draft
    close = entries["hplus.shared.focus11.close"]["text"]
    assert close.splitlines().count("Diez.") == 4
    sleep = entries["hplus.shared.focus20.enter"]["text"]
    assert (
        re.findall(r"^([\w]+)\.$", sleep, re.M)
        == (
            "Diez Once Doce Trece Catorce Quince Dieciséis Diecisiete Dieciocho Diecinueve Veinte Veinte"
        ).split()
    )
