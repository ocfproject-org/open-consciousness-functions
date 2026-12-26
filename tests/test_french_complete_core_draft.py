"""Provisional French Core sources stay complete without enabling official delivery."""

from pathlib import Path

import pytest
import yaml
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import LOCALES_DIR, REPO_ROOT
from ocf_tools.public_site_export import export_data
from ocf_tools.utils import OCFError

pytestmark = pytest.mark.unit


def _yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_complete_french_function_drafts_keep_canonical_identities():
    catalog = LocaleCatalog()
    english = catalog.require("en-US")
    french = catalog.require("fr")
    assert len(english.localized_functions) == len(french.localized_functions) == 59
    assert english.localized_functions.keys() == french.localized_functions.keys()
    assert french.manifest["status"] == "machine"
    assert french.manifest["translation"]["reviewed_on"] is None
    convention = _yaml(REPO_ROOT / "docs/locale-conventions/fr.yaml")
    assert convention["prefix"] == "Active"
    assert "/ak.tiv/" in convention["pronunciation"]
    for identity in english.localized_functions:
        preview = preview_function("fr", identity, catalog=catalog)
        assert preview["status"] == "provisional"
        assert preview["production_authorized"] is False
        assert preview["official_audio_available"] is False


def test_french_draft_has_named_distinct_access_cues_but_public_export_stays_gated():
    directory = LOCALES_DIR / "fr"
    shared = _yaml(directory / "shared-session-003.yaml")["entries"]
    opened = shared["hplus.shared.state-cue.access-open"]
    closed = shared["hplus.shared.state-cue.access-close"]
    assert opened["text"].startswith("Active ")
    assert closed["text"].startswith("Active ")
    assert opened["text"] != closed["text"]
    assert opened["status"] == closed["status"] == "draft"
    assert "hplus.optional.affirmation.gateway" not in shared
    assert "hplus.optional.affirmation.synccreation" not in shared
    manifest = _yaml(directory / "manifest.yaml")
    registrations = [
        row for row in manifest["resources"] if row["file"] == "shared-session-003.yaml"
    ]
    assert [row.get("revision") for row in registrations] == ["OCF-SHARED-SESSION-003"]
    catalog = LocaleCatalog()
    private_revision = catalog.with_revision("OCF-SHARED-SESSION-003", "fr").require("fr")
    primary = catalog.require("fr")
    for key in ("hplus.shared.state-cue.access-open", "hplus.shared.state-cue.access-close"):
        assert key not in primary.entries
        assert private_revision.entries[key].status == "draft"
        assert private_revision.entries[key].text == shared[key]["text"]
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="0" * 40, locale="fr")


@pytest.mark.parametrize(
    "key",
    [
        "hplus.optional.energy-ball.v3.begin",
        "hplus.optional.energy-ball.v3.complete",
        "hplus.shared.settling.brief",
    ],
)
def test_french_shared_cue_drafts_cannot_cross_owner_or_production(key):
    from dataclasses import replace

    from ocf_tools.cue_templates import CueTemplateError, expand

    catalog = LocaleCatalog()
    entry = catalog.require("fr").entries[key]
    text, refs = expand(entry, "fr", catalog, draft_review=True)
    assert "Active" in text
    assert refs and all(ref["provenance"]["production_authorized"] is False for ref in refs)
    with pytest.raises(CueTemplateError):
        expand(entry, "fr", catalog)
    with pytest.raises(CueTemplateError):
        expand(entry, "es", catalog, draft_review=True)
    with pytest.raises(CueTemplateError):
        expand(replace(entry, file="imposter.yaml"), "fr", catalog, draft_review=True)
    with pytest.raises(CueTemplateError):
        expand(entry, "fr", catalog, draft_review=True, external_locale="en-US")


@pytest.mark.parametrize(
    "template", ["OCF-TPL-SESSION-HPLUS-LOCKED-007", "OCF-TPL-SESSION-HPLUS-LOCKED-008"]
)
def test_french_complete_session_preview_is_exact_and_nonproduction(template):
    from ocf_tools.complete_text_preview import preview_complete_text

    value = preview_complete_text("fr", "OCF-EXP-007", template=template)
    assert value["locale"] == "fr" and value["status"] == "provisional"
    assert value["production_authorized"] is value["official_audio_available"] is False
    assert value["template"]["id"] == template
    events = {row["id"]: row for row in value["events"]}
    assert events["open.prepare"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-OPEN"
    assert events["close.close"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-CLOSE"
    assert events["return.descent"]["source"] == "function"
    assert all("{{" not in row["text"] for row in value["events"])


@pytest.mark.parametrize(
    ("filename", "key", "expected"),
    [
        ("relaxation-short-001.yaml", "hplus.shared.relaxation.short.six", "Six."),
        ("preparation-learning.yaml", "focus.count.six", "Six."),
        ("hplus-focus10.yaml", "hplus.shared.focus10.enter", "10"),
        ("hplus-focus11-open.yaml", "hplus.shared.focus11.open", "11"),
    ],
)
def test_french_exact_spelling_and_numeric_markers_remain_nonnarrating_drafts(
    filename, key, expected
):
    from ocf_tools.shared_text_preview import preview_shared

    result = preview_shared("fr", filename)
    assert result["official_audio_available"] is result["production_authorized"] is False
    assert next(row["text"] for row in result["entries"] if row["key"] == key) == expected


@pytest.mark.parametrize(
    ("locale", "key"),
    [
        ("fr", "hplus.shared.relaxation.short.seven"),
        ("pt-BR", "hplus.shared.relaxation.short.six"),
    ],
)
def test_unchanged_source_guard_still_rejects_other_words_and_locales(monkeypatch, locale, key):
    from copy import deepcopy

    from ocf_tools import shared_text_preview

    filename = "relaxation-short-001.yaml"
    source = _yaml(LOCALES_DIR / "en-US" / filename)["entries"][key]["text"]
    read = shared_text_preview._document

    def spoof(path, *, root):
        raw, value = read(path, root=root)
        if path.parent.name == locale and path.name == filename:
            value = deepcopy(value)
            value["entries"][key]["text"] = source
        return raw, value

    monkeypatch.setattr(shared_text_preview, "_document", spoof)
    with pytest.raises(OCFError, match="unchanged source wording"):
        shared_text_preview.preview_shared(locale, filename)
