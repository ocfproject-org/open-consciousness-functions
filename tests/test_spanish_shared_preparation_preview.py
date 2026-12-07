"""Spanish shared-session drafts preserve English structure and cue references."""

import yaml
from ocf_tools.cue_templates import scan
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT


def test_spanish_shared_drafts_keep_exact_keys_and_unresolved_dependencies():
    base = REPO_ROOT / "locales"

    def data(locale, filename):
        return yaml.safe_load((base / locale / filename).read_bytes())["entries"]

    for name, total in [("relaxation-short-001.yaml", 11), ("ordered-preparation-001.yaml", 13)]:
        english, spanish = data("en-US", name), data("es", name)
        assert list(spanish) == list(english)
        assert len(spanish) == total
        for key, entry in spanish.items():
            source = english[key]
            assert entry["status"] == "draft"
            assert entry.get("cue_template") == source.get("cue_template")
            if entry.get("cue_template"):
                assert [v["symbol"] for v in scan(entry["text"]) if "symbol" in v] == [
                    v["symbol"] for v in scan(source["text"]) if "symbol" in v
                ]

    catalog = LocaleCatalog()
    pack = catalog.require("es")
    assert pack.get("hplus.shared.relaxation.short.one").text == "Uno."
    assert pack.get("hplus.shared.relaxation.short.ten").text == "Diez."
    assert pack.get("hplus.shared.settling.brief") is None
