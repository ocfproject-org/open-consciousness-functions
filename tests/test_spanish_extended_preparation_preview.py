"""Pin Spanish preparation drafts to the exact canonical sources."""

import re
from collections import Counter
from copy import deepcopy

import pytest
import yaml
from ocf_tools.cue_templates import scan
from ocf_tools.locale_session_worklist import narration_draft, worklist
from ocf_tools.paths import REPO_ROOT


@pytest.mark.parametrize(
    ("name", "revision"),
    [
        ("relaxation-long-002.yaml", "OCF-SHARED-SESSION-003"),
        ("optional-preparation-003.yaml", None),
    ],
)
def test_spanish_preparation_keeps_cadence_and_symbolic_cues(name, revision):
    locale_root = REPO_ROOT / "locales"
    draft = yaml.safe_load((locale_root / "es" / name).read_bytes())
    source = yaml.safe_load((locale_root / "en-US" / name).read_bytes())
    assert draft["locale"] == "es"
    assert list(draft["entries"]) == list(source["entries"])
    assert all(row["status"] == "draft" for row in draft["entries"].values())
    manifest = yaml.safe_load((locale_root / "es" / "manifest.yaml").read_bytes())
    assert not any(row["file"] == name for row in manifest["resources"])

    expected = worklist(REPO_ROOT, "es")
    returned = deepcopy(expected)
    (batch,) = [b for b in returned["batches"] if (b["file"], b["revision"]) == (name, revision)]
    symbols = Counter()
    for unit in batch["units"]:
        _, key, _ = unit["path"]
        row = draft["entries"][key]
        unit["translation"] = row["text"]
        for field in ("timing", "variables", "version", "cue_template"):
            assert row.get(field) == source["entries"][key].get(field)
        if row.get("cue_template"):
            symbols.update(piece["symbol"] for piece in scan(row["text"]) if "symbol" in piece)
    rebuilt = narration_draft(REPO_ROOT, expected, returned, name, revision)
    for row in rebuilt["entries"].values():
        row.pop("notes", None)
    assert rebuilt == draft
    if revision:
        numbers = "Uno Dos Tres Cuatro Cinco Seis Siete Ocho Nueve Diez".split()
        script = "\n".join(row["text"] for row in draft["entries"].values())
        assert re.findall(r"^(" + "|".join(numbers) + r")\.$", script, re.M) == numbers
    else:
        assert symbols == Counter(
            {"cue.id.OCF-CMD-EXP-007-PRIMARY": 1, "cue.id.OCF-CMD-EXP-007-DEFLATE": 1}
        )
