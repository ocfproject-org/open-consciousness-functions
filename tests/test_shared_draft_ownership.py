"""Private shared drafts are validation inputs, never production speech."""

from dataclasses import replace

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.locale import LocaleCatalog


@pytest.fixture(scope="module")
def catalog():
    return LocaleCatalog()


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
@pytest.mark.parametrize(
    "key",
    [
        "hplus.shared.settling.brief",
        "hplus.optional.energy-ball.v3.begin",
        "hplus.optional.energy-ball.v3.complete",
    ],
)
def test_registered_shared_preview_owner_and_production_refusal(catalog, locale, key):
    entry = catalog.require(locale).entries[key]
    assert entry.status == "draft"
    text, references = expand(entry, locale, catalog, draft_review=True)
    assert text and references
    assert all(
        row["provenance"]["production_authorized"] is False
        and row["provenance"]["source_locale"] == locale
        for row in references
    )
    with pytest.raises(CueTemplateError, match="reviewed shared narration owner"):
        catalog.resource(key, locale, domain="narration", fallback=False)
    for candidate, tag, options in (
        (entry, locale, {"external_locale": "en-US"}),
        (entry, "en-US", {}),
        (replace(entry, file="unowned.yaml"), locale, {}),
        (
            replace(entry, cue_template={**entry.cue_template, "shared_resource": "spoofed"}),
            locale,
            {},
        ),
    ):
        with pytest.raises(CueTemplateError):
            expand(candidate, tag, catalog, draft_review=True, **options)
