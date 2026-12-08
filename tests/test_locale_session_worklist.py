"""Bulk translation job inputs retain all canonical session boundaries."""

from copy import deepcopy

import pytest
from ocf_tools.locale_session_worklist import narration_draft, verify, worklist
from ocf_tools.paths import REPO_ROOT
from ocf_tools.utils import OCFError


@pytest.fixture(scope="module")
def spanish():
    return worklist(REPO_ROOT, "es")


@pytest.mark.unit
def test_inventory_covers_functions_shared_preparation_and_revisioned_scripts(spanish):
    batches = spanish["batches"]
    assert len([b for b in batches if b["domain"] == "function"]) == 59
    assert len([b for b in batches if b["domain"] == "narration"]) == 18
    assert sum(unit["path"][0] == "entries" for b in batches for unit in b["units"]) == 399
    assert any(
        b["file"] == "relaxation-long-002.yaml" and b["revision"] == "OCF-SHARED-SESSION-003"
        for b in batches
    )
    assert any(b["file"] == "ordered-preparation-001.yaml" for b in batches)
    brazilian = worklist(REPO_ROOT, "pt-BR")
    assert brazilian["batches"] == spanish["batches"]
    assert brazilian["cue_convention"]["prefix"] == "Ative"
    assert spanish["cue_convention"]["prefix"] == "Activa"
    assert verify(spanish, deepcopy(spanish))["filled"] == 0


@pytest.mark.unit
def test_accepts_provisional_cue_and_script_but_never_changed_symbols(spanish):
    returned = deepcopy(spanish)
    batch = next(b for b in returned["batches"] if b["function_id"] == "OCF-BOD-010")
    unit = next(item for item in batch["units"] if item["contract"]["type"] == "symbolic")
    unit["translation"] = "Ensayo: " + unit["source"]
    assert verify(spanish, returned)["filled"] == 1
    old = "OCF-CMD-BOD-010-FOOD-LESS"
    assert old in unit["translation"]
    unit["translation"] = unit["translation"].replace(old, "OCF-CMD-BOD-010-PRIMARY")
    with pytest.raises(OCFError, match="cue reference changed"):
        verify(spanish, returned)
    unit["translation"] = None
    unit["source"] = "Changed source"
    with pytest.raises(OCFError, match="protected metadata"):
        verify(spanish, returned)


@pytest.mark.unit
def test_stale_manifest_and_english_target_fail_closed(spanish):
    with pytest.raises(OCFError, match="source or locale differs"):
        verify(spanish, spanish | {"source_manifest_sha256": "0" * 64})
    with pytest.raises(OCFError, match="non-English"):
        worklist(REPO_ROOT, "en-US")


@pytest.mark.unit
def test_materializes_only_complete_draft_narration_without_changing_source(spanish):
    returned = deepcopy(spanish)
    name = "relaxation-short-001.yaml"
    batch = next(item for item in returned["batches"] if item["file"] == name)
    with pytest.raises(OCFError, match="complete translated source"):
        narration_draft(REPO_ROOT, spanish, returned, name)
    for unit in batch["units"]:
        unit["translation"] = "Prueba: " + unit["source"]
    draft = narration_draft(REPO_ROOT, spanish, returned, name)
    assert draft["locale"] == "es"
    assert set(draft["entries"]) == {unit["path"][1] for unit in batch["units"]}
    assert {row["status"] for row in draft["entries"].values()} == {"draft"}
    assert worklist(REPO_ROOT, "es") == spanish


@pytest.mark.unit
def test_inventory_without_locale_terminology_cannot_accept_translations():
    inventory = worklist(REPO_ROOT, "fr")
    translated = deepcopy(inventory)
    translated["batches"][0]["units"][0]["translation"] = "Texto de prueba"
    assert verify(inventory, deepcopy(inventory))["filled"] == 0
    with pytest.raises(OCFError, match="settle the locale cue prefix"):
        verify(inventory, translated)


@pytest.mark.unit
def test_second_batch_cannot_choose_another_prefix_or_keep_english(spanish):
    changed = deepcopy(spanish)
    changed["cue_convention"]["prefix"] = "Otro"
    with pytest.raises(OCFError, match="source or locale differs"):
        verify(spanish, changed)
    returned = deepcopy(spanish)
    batch = next(b for b in returned["batches"] if b["function_id"] == "OCF-FND-004")
    cue = next(u for u in batch["units"] if u["path"] == ["activation", "spoken_cue", "text"])
    assert cue["source"] == "Plus Relax"
    cue["translation"] = cue["source"]
    with pytest.raises(OCFError, match="unchanged English"):
        verify(spanish, returned)
    cue["translation"] = "Activamente relájate"
    with pytest.raises(OCFError, match="not a separate word"):
        verify(spanish, returned)
    cue["translation"] = "Inicia la relajación"
    with pytest.raises(OCFError, match="does not start with the locale prefix"):
        verify(spanish, returned)
    cue["translation"] = "Activa la relajación"
    assert verify(spanish, returned)["filled"] == 1
