"""Verify the complete provisional Simplified Chinese pack without speech admission."""

import re
from pathlib import Path

import pytest
import yaml
from ocf_tools.complete_text_preview import preview_complete_text
from ocf_tools.function_catalog import structural_contract
from ocf_tools.function_text_preview import preview_function
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import LOCALES_DIR, REPO_ROOT
from ocf_tools.public_site_export import export_data
from ocf_tools.shared_state_text_preview import _WITHHELD
from ocf_tools.shared_text_preview import preview_shared
from ocf_tools.utils import OCFError

pytestmark = pytest.mark.unit
LOCALE = "zh-Hans"
_HAN = re.compile(r"[\u3400-\u9fff]")


def _yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def catalog():
    return LocaleCatalog()


def test_chinese_manifest_has_all_source_resources_and_exact_function_authority(catalog):
    en = LOCALES_DIR / "en-US"
    zh = LOCALES_DIR / LOCALE
    english = _yaml(en / "manifest.yaml")
    chinese = _yaml(zh / "manifest.yaml")
    assert chinese["status"] == "machine"
    assert chinese["translation"]["reviewed_on"] is None
    assert chinese["translation"]["source_semantic_version"] == english["semantic_version"]
    assert len(english["resources"]) == len(chinese["resources"]) == 80
    for a, b in zip(english["resources"], chinese["resources"], strict=True):
        assert {k: v for k, v in a.items() if k != "description"} == {
            k: v for k, v in b.items() if k != "description"
        }
        source = _yaml(en / a["file"])
        translated = _yaml(zh / b["file"])
        assert translated["locale"] == LOCALE
        if a["domain"] == "function":
            assert structural_contract(source) == structural_contract(translated)
            assert translated["localization"]["status"] == "needs-review"
            assert translated["audio"]["script_status"] == "draft"
        else:
            withheld = _WITHHELD if a["file"] == "shared-session-003.yaml" else set()
            assert tuple(translated["entries"]) == tuple(
                key for key in source["entries"] if key not in withheld
            )
            for value in translated["entries"].values():
                assert value["status"] == "draft"
                assert _HAN.search(value["text"]) or value["text"] in ("{count}", "{affirmation}")

    source_pack = catalog.require("en-US")
    zh_pack = catalog.require(LOCALE)
    assert len(source_pack.localized_functions) == len(zh_pack.localized_functions) == 59
    assert source_pack.localized_functions.keys() == zh_pack.localized_functions.keys()
    for identity in source_pack.localized_functions:
        value = preview_function(LOCALE, identity, catalog=catalog)
        assert value["status"] == "provisional"
        assert value["production_authorized"] is value["official_audio_available"] is False


def test_chinese_active_cues_are_distinct_and_legacy_aliases_are_unchanged():
    convention = _yaml(REPO_ROOT / "docs/locale-conventions/zh-Hans.yaml")
    assert convention["prefix"] == "启动"
    assert "qǐ dòng" in convention["pronunciation"]
    assert convention["boundary"] == "attached"
    assert not convention["exceptions"]
    seen = {}

    def record(phrase, identity):
        assert phrase.startswith("启动")
        assert phrase != "启动"
        normalized = re.sub(r"[\W_]+", "", phrase)
        assert seen.setdefault(normalized, identity) == identity

    for path in sorted((LOCALES_DIR / LOCALE).glob("OCF-*.yaml")):
        local = _yaml(path)
        source = _yaml(LOCALES_DIR / "en-US" / path.name)
        for before, after in zip(
            [source["activation"], *source["secondary_commands"]],
            [local["activation"], *local["secondary_commands"]],
            strict=True,
        ):
            identity = before["command_id"]
            assert after["command_id"] == identity
            if (
                before["control"].get("availability", "active") != "active"
                or before.get("role") == "legacy-alias"
            ):
                assert after["display_cue"]["text"] == before["display_cue"]["text"]
                continue
            record(after["display_cue"]["text"], identity)
            if after.get("spoken_cue"):
                record(after["spoken_cue"]["text"], identity)
    shared = _yaml(LOCALES_DIR / LOCALE / "shared-session-003.yaml")["entries"]
    for key in ("hplus.shared.state-cue.access-open", "hplus.shared.state-cue.access-close"):
        record(shared[key]["text"], key)
    assert len(seen) == 76
    assert (
        shared["hplus.shared.state-cue.access-open"]["text"]
        != shared["hplus.shared.state-cue.access-close"]["text"]
    )


def test_chinese_number_words_shared_state_and_publication_boundary(catalog):
    for filename, key, expected in (
        ("relaxation-short-001.yaml", "hplus.shared.relaxation.short.six", "六。"),
        ("preparation-learning.yaml", "focus.count.six", "六。"),
        ("hplus-focus10.yaml", "hplus.shared.focus10.enter", "十"),
        ("hplus-focus11-open.yaml", "hplus.shared.focus11.open", "十一"),
    ):
        result = preview_shared(LOCALE, filename)
        assert result["official_audio_available"] is result["production_authorized"] is False
        assert next(row["text"] for row in result["entries"] if row["key"] == key) == expected
    pack = catalog.require(LOCALE)
    private = catalog.with_revision("OCF-SHARED-SESSION-003", LOCALE).require(LOCALE)
    for key in ("hplus.shared.state-cue.access-open", "hplus.shared.state-cue.access-close"):
        assert key not in pack.entries
        assert private.entries[key].status == "draft"
    assert not (_WITHHELD & private.entries.keys())
    with pytest.raises(OCFError, match="complete reviewed locale"):
        export_data(source_commit="0" * 40, locale=LOCALE)


@pytest.mark.parametrize(
    "template", ["OCF-TPL-SESSION-HPLUS-LOCKED-007", "OCF-TPL-SESSION-HPLUS-LOCKED-008"]
)
def test_chinese_energy_ball_exact_nonproduction_complete_session(template):
    value = preview_complete_text(LOCALE, "OCF-EXP-007", template=template)
    assert value["locale"] == LOCALE
    assert value["status"] == "provisional"
    assert value["production_authorized"] is value["official_audio_available"] is False
    assert value["template"]["id"] == template
    events = {row["id"]: row for row in value["events"]}
    assert events["open.prepare"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-OPEN"
    assert events["close.close"]["state_cues"][0]["id"] == "OCF-SHARED-CUE-ACCESS-CLOSE"
    assert events["return.descent"]["source"] == "function"
    assert all("{{" not in row["text"] and _HAN.search(row["text"]) for row in value["events"])
    cue = _yaml(LOCALES_DIR / LOCALE / "OCF-EXP-007-Energy-Ball.yaml")
    assert cue["activation"]["spoken_cue"]["text"] == "启动能量球"
    assert cue["secondary_commands"][0]["spoken_cue"]["text"] == "启动收回能量球"
    assert "不会叠加或扩大" in cue["activation"]["explanation"]["text"]
