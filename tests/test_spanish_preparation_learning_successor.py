"""Check the Spanish learning successor without changing historical or spoken sources."""

import re
from copy import deepcopy

import pytest
import yaml
from ocf_tools.cue_templates import scan
from ocf_tools.locale_session_worklist import narration_draft, worklist
from ocf_tools.paths import REPO_ROOT


@pytest.mark.parametrize(
    ("name", "revision"),
    [
        ("preparation-learning-002.yaml", "OCF-SHARED-SESSION-003"),
        ("hplus-shared-session-002.yaml", None),
    ],
)
def test_preparation_learning_draft_keeps_state_cue_identity_and_return(name, revision):
    locales = REPO_ROOT / "locales"
    draft = yaml.safe_load((locales / "es" / name).read_bytes())
    original = yaml.safe_load((locales / "en-US" / name).read_bytes())
    assert draft["locale"] == "es"
    assert list(draft["entries"]) == list(original["entries"])
    manifest = yaml.safe_load((locales / "es/manifest.yaml").read_bytes())
    assert not any(row["file"] == name for row in manifest["resources"])
    expected = worklist(REPO_ROOT, "es")
    returned = deepcopy(expected)
    (batch,) = [b for b in returned["batches"] if (b["file"], b["revision"]) == (name, revision)]
    cues = []
    for unit in batch["units"]:
        key = unit["path"][1]
        entry = draft["entries"][key]
        assert entry["status"] == "draft"
        for field in ("version", "cue_template", "timing"):
            assert entry.get(field) == original["entries"][key].get(field)
        unit["translation"] = entry["text"]
        if entry.get("cue_template"):
            cues.extend(piece["symbol"] for piece in scan(entry["text"]) if "symbol" in piece)
    rebuilt = narration_draft(REPO_ROOT, expected, returned, name, revision)
    for row in rebuilt["entries"].values():
        row.pop("notes", None)
    assert rebuilt == draft
    if revision:
        assert cues == ["state.access.open"] * 3
        waking = draft["entries"]["preparation.learning.v3.return"]["text"]
        assert re.findall(r"\b([A-Z][a-z]+)\.", waking) == (
            "Diez Nueve Ocho Siete Seis Cinco Cuatro Tres Dos Uno".split()
        )
    else:
        assert draft["entries"]["hplus.shared.focus20.close.ready"]["text"].endswith(
            "vigésimo estado."
        )
