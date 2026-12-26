"""Retain the exact shared-draft ownership regression after locale integration."""

from copy import deepcopy
from dataclasses import replace

import pytest
from ocf_tools import shared_text_preview
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.locale import LocaleCatalog, LocalizationError
from ocf_tools.utils import OCFError

_SHARED = (
    ("ordered-preparation-001.yaml", "hplus.shared.settling.brief"),
    ("optional-preparation-003.yaml", "hplus.optional.energy-ball.v3.begin"),
    ("optional-preparation-003.yaml", "hplus.optional.energy-ball.v3.complete"),
)


@pytest.fixture(scope="module")
def catalog():
    return LocaleCatalog()


@pytest.mark.parametrize("locale", ["es", "pt-BR", "zh-Hans", "hi"])
@pytest.mark.parametrize(("filename", "key"), _SHARED)
def test_private_shared_selection_cannot_override_symbolic_ownership(
    locale, filename, key, monkeypatch
):
    # The plan-scoped reader accepts a key selection, not new ownership.
    # These exact shared resources are symbolic, therefore selection does
    # not grant the reader permission to expand them or emit speech.
    with pytest.raises(OCFError, match="symbolic cues are not available"):
        shared_text_preview._preview_shared(locale, filename, selected_keys=(key,))

    document = shared_text_preview._document

    def spoof(path, *, root):
        raw, value = document(path, root=root)
        if path.parent.name == locale and path.name == filename:
            value = deepcopy(value)
            value["entries"][key]["cue_template"]["shared_resource"] = "spoofed"
        return raw, value

    monkeypatch.setattr(shared_text_preview, "_document", spoof)
    with pytest.raises(OCFError, match="draft changed source cue_template"):
        shared_text_preview._preview_shared(locale, filename, selected_keys=(key,))


@pytest.mark.parametrize("locale", ["pt-BR", "fr", "zh-Hans", "hi"])
@pytest.mark.parametrize(("filename", "key"), _SHARED)
def test_exact_draft_reports_local_provenance_without_speech(catalog, filename, key, locale):
    pack = catalog.require(locale)
    entry = pack.entries[key]
    assert entry.file == filename
    assert entry.status == "draft"
    text, references = expand(entry, locale, catalog, draft_review=True)
    assert text and references
    assert all(
        row["provenance"]["production_authorized"] is False
        and row["provenance"]["source_locale"] == locale
        and row["provenance"]["shared_resource"] == key
        for row in references
    )
    with pytest.raises(CueTemplateError, match="reviewed shared narration owner"):
        catalog.resource(key, locale, domain="narration", fallback=False)
    for candidate, tag, options in (
        (entry, locale, {"external_locale": "en-US"}),
        (entry, "es", {}),
        (replace(entry, file="unowned.yaml"), locale, {}),
        (
            replace(entry, cue_template={**entry.cue_template, "shared_resource": "spoofed"}),
            locale,
            {},
        ),
    ):
        with pytest.raises(CueTemplateError):
            expand(candidate, tag, catalog, draft_review=True, **options)


@pytest.mark.parametrize(("filename", "key"), _SHARED)
def test_spanish_exact_drafts_remain_unregistered_not_english_fallback(catalog, filename, key):
    pack = catalog.require("es")
    assert key not in pack.entries
    assert filename not in {row["file"] for row in pack.manifest["resources"]}
    with pytest.raises(LocalizationError):
        catalog.resource(key, "es", domain="narration", fallback=False)
