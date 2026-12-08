"""The Spanish preview follows every default canonical narration event."""

from copy import deepcopy

import pytest
from ocf_tools import complete_text_preview as preview
from ocf_tools.utils import OCFError


@pytest.fixture(scope="module")
def canonical():
    return preview.build_complete_session_plan(
        "OCF-BOD-010", locale="en-US", template="OCF-TPL-SESSION-HPLUS-LOCKED-007"
    )


def test_nutricia_default_preview_covers_each_event_and_keeps_scope(canonical, monkeypatch):
    monkeypatch.setattr(preview, "build_complete_session_plan", lambda *args, **kwargs: canonical)
    result = preview.preview_complete_text("es", "OCF-BOD-010")
    assert result["locale"] == "es" and result["status"] == "provisional"
    assert result["official_audio_available"] is result["production_authorized"] is False
    assert result["scope"] == "default-narration-text-only"
    assert result["template"]["id"] == "OCF-TPL-SESSION-HPLUS-LOCKED-007"
    expected = [row["id"] for row in canonical["narration_resources"]]
    assert [row["id"] for row in result["events"]] == expected
    assert len(expected) == 32
    events = {row["id"]: row for row in result["events"]}
    assert "Activa el acceso a Once" in events["open.prepare"]["text"]
    assert "Activa el cierre del acceso a Once" in events["close.close"]["text"]
    assert events["focus20-enter.calm"]["text"].endswith("vigésimo estado.")
    assert events["return.begin"]["source"] == "hplus-waking-return.yaml"
    assert "Activa el modo de menor retención" in events["focus11-body.pass-1"]["text"]
    assert events["focus11-body.pass-1"]["text"] == events["sleep20-body.pass-2"]["text"]
    assert {
        row["section"] for row in result["events"] if row["source"] == "relaxation-long-002.yaml"
    } == {"relaxation"}
    assert all(
        set(row) == {"id", "section", "key", "source", "text", "state_cues"}
        and "{{" not in row["text"]
        and "Plus Eleven Access" not in row["text"]
        for row in result["events"]
    )


def test_missing_exact_locale_never_uses_another_language():
    with pytest.raises(OCFError, match="no locale pack for.*es-MX"):
        preview.preview_complete_text("es-MX", "OCF-BOD-010")


def test_required_event_without_a_source_fails_closed(canonical, monkeypatch):
    altered = deepcopy(canonical)
    altered["narration_resources"].pop(0)
    monkeypatch.setattr(preview, "build_complete_session_plan", lambda *args, **kwargs: altered)
    with pytest.raises(OCFError, match="ambiguous or missing canonical narration"):
        preview.preview_complete_text("es", "OCF-BOD-010")


def test_current_native_template_has_unnumbered_prep_and_exactly_one_initial_count():
    template = "OCF-TPL-SESSION-HPLUS-LOCKED-008"
    result = preview.preview_complete_text("es", "OCF-BOD-010", template=template)
    assert result["template"]["id"] == template
    assert len(result["events"]) == 43
    prefix = result["events"][:17]
    assert [item["section"] for item in prefix] == [
        "function-opener",
        "body-comfort",
        "transmutation-box",
        "transmutation-box",
        "transmutation-box",
        *(["relaxation"] * 11),
        "focus-ten",
    ]
    assert all(item["key"].startswith("hplus.shared.settling.") for item in prefix[5:16])
    assert [row["text"].splitlines()[0] for row in result["events"][17:27]] == [
        number + "." for number in "Uno Dos Tres Cuatro Cinco Seis Siete Ocho Nueve Diez".split()
    ]
    assert all(row["source"] == "relaxation-short-001.yaml" for row in result["events"][17:27])
    assert result["events"][27]["id"] == "focus-ten.ready"
    assert all("{{" not in row["text"] for row in result["events"])
    assert result["official_audio_available"] is result["production_authorized"] is False


def test_ordered_preview_does_not_resolve_unselected_external_cue():
    name = "ordered-preparation-001.yaml"
    with pytest.raises(OCFError, match="symbolic cues are not available"):
        preview.preview_shared("es", name)
    selected = {"hplus.shared.focus10.approach"}
    result = preview.preview_shared("es", name, keys=selected)
    assert [item["key"] for item in result["entries"]] == list(selected)
    with pytest.raises(OCFError, match="belong to the exact source"):
        preview.preview_shared("es", name, keys={"missing"})
