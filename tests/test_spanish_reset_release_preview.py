"""Complete batch-authored Spanish text preserves official English behavior."""

import pytest
from ocf_tools.cue_templates import CueTemplateError, expand
from ocf_tools.function_catalog import completeness, structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog
from ocf_tools.release import _function_title


@pytest.mark.parametrize(
    ("identity", "english", "title", "cue"),
    [
        ("OCF-FND-005", "Reset", "Restablecer", "Activa el restablecimiento"),
        ("OCF-FND-006", "Release", "Finalizar", "Activa el cierre temporal"),
    ],
)
def test_complete_spanish_draft_does_not_promote_narration(identity, english, title, cue):
    catalog = LocaleCatalog()
    assert not catalog.problems
    source = catalog.require("en-US").localized_functions[identity]
    pack = catalog.require("es")
    draft = pack.localized_functions[identity]
    assert structural_contract(draft) == structural_contract(source)
    assert completeness(draft, source) == {"status": "needs-review", "missing": []}
    assert draft["audio"]["script_status"] == "draft"
    assert draft["title"]["text"] == title
    assert draft["activation"]["spoken_cue"]["text"] == cue
    assert draft["activation"]["display_cue"]["text"] == cue.upper()
    assert all("observed_phrase" not in row for row in draft["record_metadata"]["commands"])
    preview = preview_function("es", identity, catalog=catalog)
    assert preview["production_authorized"] is preview["official_audio_available"] is False
    assert [section["role"] for section in preview["script_sections"]] == [
        "opener",
        "function-body",
        "closer",
    ]
    for key, row in draft["entries"].items():
        assert row["status"] == "draft"
        if pack.get(key).cue_template is not None:
            text, references = expand(pack.get(key), "es", catalog, draft_review=True)
            assert cue in text
            assert all(not ref["provenance"]["production_authorized"] for ref in references)
            with pytest.raises(CueTemplateError, match="requires locale terminology review"):
                expand(pack.get(key), "es", catalog)
    resolved, receipt = _function_title(identity, "es", catalog)
    assert resolved == english and receipt["fallback"] and receipt["resolved_locale"] == "en-US"
