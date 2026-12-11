"""Bulk translation job inputs retain all canonical session boundaries."""

from copy import deepcopy

import pytest
import yaml
from ocf_tools.function_catalog import structural_contract
from ocf_tools.locale_session_worklist import function_draft, narration_draft, verify, worklist
from ocf_tools.paths import REPO_ROOT
from ocf_tools.utils import OCFError
from ocf_tools.validators import _load_schema, validate_against_schema


@pytest.fixture(scope="module")
def spanish():
    return worklist(REPO_ROOT, "es")


@pytest.mark.unit
def test_inventory_covers_functions_shared_preparation_and_revisioned_scripts(spanish):
    batches = spanish["batches"]
    assert len([b for b in batches if b["domain"] == "function"]) == 60
    assert len([b for b in batches if b["domain"] == "narration"]) == 18
    assert sum(unit["path"][0] == "entries" for b in batches for unit in b["units"]) == 402
    sprout = next(batch for batch in batches if batch.get("function_id") == "OCF-BOD-016")
    assert sum(unit["path"][0] == "entries" for unit in sprout["units"]) == 3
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


@pytest.mark.unit
def test_complete_function_materializer_preserves_source_data_and_requires_every_field(spanish):
    returned = deepcopy(spanish)
    assert returned["schema_version"] == 4
    batch = next(b for b in returned["batches"] if b["function_id"] == "OCF-FND-004")
    filename = batch["file"]
    assert len(batch["units"]) == 33
    fields = {u["path"][0] for u in batch["units"]}
    assert {
        "metadata_entries",
        "category_labels",
        "tags",
        "common_uses",
        "relationships",
        "changelog",
    } <= fields
    assert any(
        unit["path"][:2] == ["safety", "notes"]
        for resource in spanish["batches"]
        for unit in resource["units"]
    )
    assert len({tuple(u["path"]) for u in batch["units"]}) == len(batch["units"])
    for unit in batch["units"]:
        unit["translation"] = "Activa ensayo" if unit["active_cue"] else "Prueba: " + unit["source"]
    missing = next(u for u in batch["units"] if u["path"][0] == "common_uses")
    translated = missing["translation"]
    missing["translation"] = None
    with pytest.raises(OCFError, match="complete translated function"):
        function_draft(REPO_ROOT, spanish, returned, filename)
    missing["translation"] = translated
    localized = function_draft(REPO_ROOT, spanish, returned, filename)
    english = yaml.safe_load((REPO_ROOT / "locales/en-US" / filename).read_text(encoding="utf-8"))
    assert not validate_against_schema(localized, _load_schema("localized-function.schema.json"))
    assert structural_contract(localized) == structural_contract(english)
    assert localized["locale"] == "es"
    assert localized["audio"]["script_status"] == "draft"
    assert localized["localization"]["status"] == "needs-review"
    assert localized["editorial"]["command_review"] == "needs-review"
    assert not any("observed_phrase" in row for row in localized["record_metadata"]["commands"])
    assert all(row["status"] == "draft" for row in localized["entries"].values())
    assert localized["common_uses"][0]["text"].startswith("Prueba:")
    assert localized["common_uses"][0]["status"] == "draft"
    assert localized["relationships"]["complementary_functions"][0]["function_id"] == "OCF-EMO-001"
    assert worklist(REPO_ROOT, "es") == spanish


@pytest.mark.unit
@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_every_function_materializes_from_schema_valid_authority(locale):
    expected = worklist(REPO_ROOT, locale)
    edited = deepcopy(expected)
    batches = [b for b in edited["batches"] if b["domain"] == "function"]
    prefix = edited["cue_convention"]["prefix"]
    schema = _load_schema("localized-function.schema.json")
    for batch in batches:
        for index, unit in enumerate(batch["units"]):
            marker = prefix if unit["active_cue"] else "Preview:"
            unit["translation"] = f"{marker} {index} {unit['source']}"
    for batch in batches:
        draft = function_draft(REPO_ROOT, expected, edited, batch["file"])
        errors = validate_against_schema(draft, schema)
        assert not errors, (batch["file"], errors)
        for unit in batch["units"]:
            cursor = draft
            for key in unit["path"]:
                cursor = cursor[key]
            assert cursor == unit["translation"], (batch["file"], unit["path"])


@pytest.mark.unit
@pytest.mark.parametrize(
    ("locale", "condition"),
    [
        ("es", "Elige deliberadamente un patrón no deseado y sigue el procedimiento del comando."),
        ("pt-BR", "Escolha deliberadamente um padrão indesejado e siga o procedimento do comando."),
    ],
)
def test_dissolve_requires_localized_trigger_prose(locale, condition):
    expected = worklist(REPO_ROOT, locale)
    edited = deepcopy(expected)
    batch = next(row for row in edited["batches"] if row["function_id"] == "OCF-EXP-003")
    source = "Deliberate selection of an unwanted pattern followed by the command procedure."
    trigger = next(u for u in batch["units"] if u["path"] == ["lifecycle", "trigger_conditions", 0])
    assert trigger["source"] == source
    prefix = edited["cue_convention"]["prefix"]
    for unit in batch["units"]:
        if unit is not trigger:
            unit["translation"] = (
                (prefix if unit["active_cue"] else "Preview:") + " " + unit["source"]
            )
    with pytest.raises(OCFError, match="complete translated function"):
        function_draft(REPO_ROOT, expected, edited, batch["file"])
    trigger["translation"] = condition
    draft = function_draft(REPO_ROOT, expected, edited, batch["file"])
    original = yaml.safe_load((REPO_ROOT / "locales/en-US" / batch["file"]).read_bytes())
    assert original["lifecycle"]["trigger_conditions"] == [source]
    assert draft["lifecycle"]["trigger_conditions"] == [condition]
    assert structural_contract(original) == structural_contract(draft)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("locale", "open_phrase", "close_phrase"),
    [
        ("es", "Activa el acceso a Once", "Activa el cierre del acceso a Once"),
        ("pt-BR", "Ative o acesso ao Onze", "Ative o encerramento do acesso ao Onze"),
    ],
)
def test_shared_state_literal_cues_require_distinct_locale_prefixes(
    locale, open_phrase, close_phrase
):
    expected = worklist(REPO_ROOT, locale)
    returned = deepcopy(expected)
    batch = next(row for row in returned["batches"] if row["file"] == "shared-session-003.yaml")
    assert batch["revision"] == "OCF-SHARED-SESSION-003"
    open_cue, close_cue = [unit for unit in batch["units"] if unit.get("shared_cue_id")]
    for cue, role, phrase in (
        (open_cue, "OPEN", open_phrase),
        (close_cue, "CLOSE", close_phrase),
    ):
        assert cue["shared_cue_id"] == f"OCF-SHARED-CUE-ACCESS-{role}"
        assert cue["active_cue"] and cue["command_id"] is None
        cue["translation"] = cue["source"]
        with pytest.raises(OCFError, match="unchanged English"):
            verify(expected, returned)
        cue["translation"] = "Iniciar"
        with pytest.raises(OCFError, match="does not start with the locale prefix"):
            verify(expected, returned)
        cue["translation"] = phrase
    assert verify(expected, returned)["filled"] == 2
    close_cue["translation"] = open_phrase.upper()
    with pytest.raises(OCFError, match="must be distinct"):
        verify(expected, returned)
    close_cue["translation"] = close_phrase
    close_cue["shared_cue_id"] = open_cue["shared_cue_id"]
    with pytest.raises(OCFError, match="protected metadata"):
        verify(expected, returned)
    legacy = next(row for row in expected["batches"] if row["function_id"] == "OCF-FND-001")
    variant = next(
        row
        for row in legacy["units"]
        if row["command_id"] == "OCF-CMD-FND-001-ACCESS-CLOSE" and row["path"][-2] == "spoken_cue"
    )
    assert variant["source"] == "plus, release, eleven, access"
    assert "shared_cue_id" not in variant
