"""Historical Spanish default-text checks retained without admitting withheld words."""

import re

import yaml
from ocf_tools.complete_text_preview import preview_complete_text
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_state_text_preview import _WITHHELD, _preview_state_text

_NAME = "shared-session-003.yaml"
_REVISION = "OCF-SHARED-SESSION-003"


def test_retained_spanish_v3_structure_cues_and_exact_count_cadence():
    root = REPO_ROOT / "locales"
    source = yaml.safe_load((root / "en-US" / _NAME).read_bytes())["entries"]
    draft = yaml.safe_load((root / "es" / _NAME).read_bytes())["entries"]
    # The historical source-specific affirmations remain withheld;
    # retain every other canonical key in its original order.
    assert len(draft) == 22
    assert list(draft) == [key for key in source if key not in _WITHHELD]
    for key, row in draft.items():
        assert row["status"] == "draft"
        for field in ("version", "timing", "cue_template", "variables"):
            assert row.get(field) == source[key].get(field)

    keys = (
        "hplus.shared.focus11.open.prepare",
        "hplus.shared.focus11.close",
        "hplus.shared.focus20.enter",
    )
    preview = _preview_state_text("es", _NAME, _REVISION, selected_keys=keys)
    assert preview["official_audio_available"] is preview["production_authorized"] is False
    assert [row["key"] for row in preview["entries"]] == list(keys)
    opened, closed, sleep = preview["entries"]
    assert "Activa el acceso a Once" in opened["text"]
    assert "Activa el cierre del acceso a Once" in closed["text"]
    assert closed["text"].splitlines().count("Diez.") == 4
    assert (
        re.findall(r"^([\w]+)\.$", sleep["text"], re.M)
        == (
            "Diez Once Doce Trece Catorce Quince Dieciséis Diecisiete Dieciocho Diecinueve Veinte Veinte"
        ).split()
    )


def test_spanish_locked_007_default_text_keeps_exact_legacy_session_shape():
    result = preview_complete_text("es", "OCF-BOD-010", template="OCF-TPL-SESSION-HPLUS-LOCKED-007")
    assert len(result["events"]) == 32
    assert result["locale"] == "es"
    assert result["status"] == "provisional"
    assert result["official_audio_available"] is result["production_authorized"] is False
    events = {row["id"]: row for row in result["events"]}
    assert "Activa el acceso a Once" in events["open.prepare"]["text"]
    assert "Activa el cierre del acceso a Once" in events["close.close"]["text"]
    assert events["focus20-enter.calm"]["text"].endswith("vigésimo estado.")
    assert events["return.begin"]["source"] == "hplus-waking-return.yaml"
    body = events["focus11-body.pass-1"]["text"]
    assert "Activa el modo de menor retención" in body
    assert body == events["sleep20-body.pass-2"]["text"]
    assert {
        row["section"] for row in result["events"] if row["source"] == "relaxation-long-002.yaml"
    } == {"relaxation"}
    assert all(
        set(row) == {"id", "section", "key", "source", "text", "state_cues"}
        and "{{" not in row["text"]
        for row in result["events"]
    )
