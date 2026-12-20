"""Provisional Spanish Core sources stay complete without enabling official delivery."""

from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import LOCALES_DIR, REPO_ROOT
from ocf_tools.public_site_export import export_data
from ocf_tools.utils import OCFError
from ocf_tools.validators import validate_locale_packs

pytestmark = pytest.mark.unit


def _yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_complete_spanish_function_drafts_keep_canonical_identities():
    catalog = LocaleCatalog()
    english = catalog.require("en-US")
    spanish = catalog.require("es")
    assert len(english.localized_functions) == len(spanish.localized_functions) == 59
    assert english.localized_functions.keys() == spanish.localized_functions.keys()
    assert spanish.manifest["status"] == "machine"
    assert spanish.manifest["translation"]["reviewed_on"] is None
    convention = _yaml(REPO_ROOT / "docs/locale-conventions/es.yaml")
    assert convention["prefix"] == "Activa"
    assert "ac-TI-va" in convention["pronunciation"]
    for identity in english.localized_functions:
        preview = preview_function("es", identity, catalog=catalog)
        assert preview["status"] == "provisional"
        assert preview["production_authorized"] is False
        assert preview["official_audio_available"] is False


def test_spanish_draft_has_named_distinct_access_cues_but_public_export_stays_gated():
    directory = LOCALES_DIR / "es"
    shared = _yaml(directory / "shared-session-003.yaml")["entries"]
    opened = shared["hplus.shared.state-cue.access-open"]
    closed = shared["hplus.shared.state-cue.access-close"]
    assert opened["text"].startswith("Activa ")
    assert closed["text"].startswith("Activa ")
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
    private_revision = catalog.with_revision("OCF-SHARED-SESSION-003", "es").require("es")
    primary = catalog.require("es")
    for key in ("hplus.shared.state-cue.access-open", "hplus.shared.state-cue.access-close"):
        assert key not in primary.entries
        assert private_revision.entries[key].status == "draft"
        assert private_revision.entries[key].text == shared[key]["text"]
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="0" * 40, locale="es")


def test_spanish_provisional_title_does_not_enter_strict_rendering():
    catalog = LocaleCatalog()
    key = "hplus.function.ocf-exp-007.guided-healing-start"
    narration = catalog.require("es").entries[key]
    assert expand(narration, "es", catalog, draft_review=True)[0]
    with pytest.raises(CueTemplateError, match="localized title requires review"):
        expand(narration, "es", catalog)


def test_spanish_validator_does_not_allow_active_english_or_changed_historical_alias():
    catalog = LocaleCatalog()
    entries = catalog.require("es").entries
    active = "commands.ocf-cmd-bod-004-primary.display-cue"
    historical = "commands.ocf-cmd-bod-004-legacy-01.display-cue"
    entries[active] = replace(entries[active], text=entries[historical].text)
    entries[historical] = replace(entries[historical], text="PLUS-NOTACANONICALCOMMAND")
    issues = validate_locale_packs(catalog).errors
    rejected = {
        issue.message.split(":", 1)[0] for issue in issues if issue.code == "locale-command-invalid"
    }
    assert {active, historical} <= rejected
