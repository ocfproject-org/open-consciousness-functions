"""Spanish Relax keeps complete draft text without promoting a recording."""

import hashlib

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT
from ocf_tools.release import _function_title


@pytest.mark.integration
def test_spanish_relax_is_exact_locale_draft_without_release_promotion():
    identity = "OCF-FND-004"
    c = LocaleCatalog()
    assert not c.problems
    en = c.require("en-US").localized_functions[identity]
    pack = c.require("es")
    es = pack.localized_functions[identity]
    assert structural_contract(es) == structural_contract(en)
    assert completeness(es, en) == {"status": "needs-review", "missing": []}
    assert es["title"]["text"] == "Relajación"
    assert es["audio"]["script_status"] == "draft"
    assert es["activation"]["spoken_cue"]["text"] == "Activa la relajación"
    assert es["activation"]["display_cue"]["text"] == "ACTIVA LA RELAJACIÓN"
    filename = pack.localized_function_files[identity]
    raw_en = (REPO_ROOT / "locales/en-US" / filename).read_bytes()
    source_hash = hashlib.sha256(raw_en).hexdigest()
    assert f"# Pinned English source SHA-256: {source_hash}" in (
        REPO_ROOT / "locales/es" / filename
    ).read_text(encoding="utf-8")
    assert list(es["entries"]) == list(en["entries"])
    for key, row in es["entries"].items():
        assert row["status"] == "draft"
        assert row["text"] != en["entries"][key]["text"]
        assert row.get("cue_template") == en["entries"][key].get("cue_template")
        entry = pack.get(key)
        if entry.cue_template is not None:
            text, refs = expand(entry, "es", c, draft_review=True)
            assert "Activa la relajación" in text and "Plus Relax" not in text
            assert all(not ref["provenance"]["production_authorized"] for ref in refs)
            with pytest.raises(CueTemplateError, match="requires locale terminology review"):
                expand(entry, "es", c)
    title, receipt = _function_title(identity, "es", c)
    assert title == "Relax" and receipt["fallback"] and receipt["resolved_locale"] == "en-US"
