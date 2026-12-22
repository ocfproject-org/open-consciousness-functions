"""Provisional Brazilian Portuguese Core sources stay complete without enabling official delivery."""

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


def test_complete_portuguese_function_drafts_keep_canonical_identities():
    catalog = LocaleCatalog()
    english = catalog.require("en-US")
    portuguese = catalog.require("pt-BR")
    assert len(english.localized_functions) == len(portuguese.localized_functions) == 59
    assert english.localized_functions.keys() == portuguese.localized_functions.keys()
    assert portuguese.manifest["status"] == "machine"
    assert portuguese.manifest["translation"]["reviewed_on"] is None
    convention = _yaml(REPO_ROOT / "docs/locale-conventions/pt-BR.yaml")
    assert convention["prefix"] == "Ative"
    assert "a-TI-ve" in convention["pronunciation"]
    for identity in english.localized_functions:
        preview = preview_function("pt-BR", identity, catalog=catalog)
        assert preview["status"] == "provisional"
        assert preview["production_authorized"] is False
        assert preview["official_audio_available"] is False


def test_portuguese_draft_has_named_distinct_access_cues_but_public_export_stays_gated():
    directory = LOCALES_DIR / "pt-BR"
    shared = _yaml(directory / "shared-session-003.yaml")["entries"]
    opened = shared["hplus.shared.state-cue.access-open"]
    closed = shared["hplus.shared.state-cue.access-close"]
    assert opened["text"].startswith("Ative ")
    assert closed["text"].startswith("Ative ")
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
    private_revision = catalog.with_revision("OCF-SHARED-SESSION-003", "pt-BR").require("pt-BR")
    primary = catalog.require("pt-BR")
    for key in ("hplus.shared.state-cue.access-open", "hplus.shared.state-cue.access-close"):
        assert key not in primary.entries
        assert private_revision.entries[key].status == "draft"
        assert private_revision.entries[key].text == shared[key]["text"]
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="0" * 40, locale="pt-BR")


@pytest.mark.parametrize(
    "key",
    [
        "hplus.optional.energy-ball.v3.begin",
        "hplus.optional.energy-ball.v3.complete",
        "hplus.shared.settling.brief",
    ],
)
def test_portuguese_shared_cue_drafts_cannot_cross_owner_or_production(key):
    from dataclasses import replace

    from ocf_tools.cue_templates import CueTemplateError, expand

    catalog = LocaleCatalog()
    entry = catalog.require("pt-BR").entries[key]
    text, refs = expand(entry, "pt-BR", catalog, draft_review=True)
    assert "Ative" in text
    assert refs and all(ref["provenance"]["production_authorized"] is False for ref in refs)
    with pytest.raises(CueTemplateError):
        expand(entry, "pt-BR", catalog)
    with pytest.raises(CueTemplateError):
        expand(entry, "es", catalog, draft_review=True)
    with pytest.raises(CueTemplateError):
        expand(replace(entry, file="imposter.yaml"), "pt-BR", catalog, draft_review=True)
    with pytest.raises(CueTemplateError):
        expand(entry, "pt-BR", catalog, draft_review=True, external_locale="en-US")
