"""Exact localized default-session preview, not render or publication admission."""

from copy import deepcopy

import pytest
from ocf_tools import complete_text_preview as preview
from ocf_tools.shared_state_text_preview import _WITHHELD
from ocf_tools.utils import OCFError

_FUNCTION = "OCF-BOD-010"
_TEMPLATES = ("OCF-TPL-SESSION-HPLUS-LOCKED-007", "OCF-TPL-SESSION-HPLUS-LOCKED-008")


@pytest.fixture(scope="module", params=_TEMPLATES)
def canonical(request):
    return preview.build_complete_session_plan(_FUNCTION, locale="en-US", template=request.param)


@pytest.fixture(scope="module")
def function_drafts():
    return {locale: preview.preview_function(locale, _FUNCTION) for locale in ("es", "pt-BR")}


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_default_preview_covers_every_canonical_event(
    canonical, monkeypatch, locale, function_drafts
):
    monkeypatch.setattr(preview, "preview_function", lambda loc, _id: function_drafts[loc])
    monkeypatch.setattr(preview, "build_complete_session_plan", lambda *args, **kwargs: canonical)
    template = canonical["template"]["id"]
    value = preview.preview_complete_text(locale, _FUNCTION, template=template)
    assert value["locale"] == locale and value["status"] == "provisional"
    assert value["official_audio_available"] is value["production_authorized"] is False
    assert value["scope"] == "default-narration-text-only"
    assert value["template"]["id"] == template
    assert [(row["id"], row["key"]) for row in value["events"]] == [
        (row["id"], row["key"]) for row in canonical["narration_resources"]
    ]
    assert not ({row["key"] for row in value["events"]} & _WITHHELD)
    for filename, source in value["sources"].items():
        if filename == "function":
            continue
        expected = [
            row["key"]
            for row in canonical["narration_resources"]
            if row["resource_file"] == filename
        ]
        assert source["selected_keys"] == list(dict.fromkeys(expected))
    assert all(
        "{{" not in row["text"] and "Plus Eleven Access" not in row["text"]
        for row in value["events"]
    )
    events = {row["id"]: row for row in value["events"]}
    assert events["open.prepare"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-OPEN"
    assert events["close.close"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-CLOSE"
    if template == _TEMPLATES[1]:
        count = [row for row in value["events"] if row["source"] == "relaxation-short-001.yaml"]
        assert len(count) == 10


@pytest.mark.parametrize(
    "change", ["missing", "order", "extra", "locale", "version", "owner", "named"]
)
def test_plan_selection_fails_closed(canonical, monkeypatch, change, function_drafts):
    monkeypatch.setattr(preview, "preview_function", lambda loc, _id: function_drafts[loc])
    altered = deepcopy(canonical)
    resources = altered["narration_resources"]
    if change == "missing":
        resources.pop(0)
    elif change == "order":
        resources[0], resources[1] = resources[1], resources[0]
    elif change == "extra":
        resources.append(resources[0] | {"id": "unselected"})
    elif change == "locale":
        resources[0]["locale"] = "es"
    elif change == "version":
        resources[0]["version"] = "0.0.0"
    elif change == "owner":
        resources[0]["resource_file"] = "shared-session-003.yaml"
    elif change == "named":
        item = next(row for row in resources if row["resource_file"] == "shared-session-003.yaml")
        name = sorted(_WITHHELD)[0]
        item["key"] = name
        for section in altered["template_plan"]["sections"]:
            for event in section["timeline"]:
                if event["id"] == item["id"]:
                    event["narration_key"] = name
    monkeypatch.setattr(preview, "build_complete_session_plan", lambda *args, **kwargs: altered)
    with pytest.raises(OCFError):
        preview.preview_complete_text("es", _FUNCTION, template=canonical["template"]["id"])


def test_no_arbitrary_template_or_fallback():
    with pytest.raises(OCFError, match="unsupported complete text preview"):
        preview.preview_complete_text("es", _FUNCTION, template="unknown")
    with pytest.raises(OCFError):
        preview.preview_complete_text("es-MX", _FUNCTION)


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_optional_preparation_symbols_are_exact_and_nonproduction(locale):
    from ocf_tools.shared_text_preview import _preview_shared

    keys = ("hplus.optional.resonant-tuning.v3.begin", "hplus.optional.energy-ball.v3.begin")
    value = _preview_shared(
        locale,
        "optional-preparation-003.yaml",
        selected_keys=keys,
        symbolic_resolver=lambda key, source, draft: preview._optional_symbols(
            locale, key, source, draft
        ),
    )
    assert value["production_authorized"] is value["official_audio_available"] is False
    assert [row["key"] for row in value["entries"]] == list(keys)
    energy = value["entries"][1]
    assert energy["references"] == [
        {"symbol": "cue.id.OCF-CMD-EXP-007-PRIMARY", "id": "OCF-CMD-EXP-007-PRIMARY"}
    ]
    assert "{{" not in energy["text"]
    with pytest.raises(OCFError, match="symbolic cues"):
        _preview_shared(locale, "optional-preparation-003.yaml", selected_keys=keys)


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_energy_ball_function_owned_return_is_projected(locale):
    value = preview.preview_complete_text(locale, "OCF-EXP-007", template=_TEMPLATES[1])
    events = {row["id"]: row for row in value["events"]}
    descent = events["return.descent"]
    assert descent["source"] == "function"
    assert descent["key"] == "hplus.function.ocf-exp-007.waking-descent"
    assert "Twenty." not in descent["text"]
    assert value["production_authorized"] is False
