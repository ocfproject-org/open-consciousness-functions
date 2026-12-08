"""Check the shared Spanish Focus text without enabling draft audio."""

import pytest
import yaml
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT


@pytest.mark.parametrize("name", ("hplus-focus10", "hplus-focus11-open", "hplus-focus20"))
def test_spanish_shared_focus_preview_keeps_keys_and_pacing(name):
    base = REPO_ROOT / "locales"
    source = yaml.safe_load((base / "en-US" / f"{name}.yaml").read_bytes())["entries"]
    draft = yaml.safe_load((base / "es" / f"{name}.yaml").read_bytes())
    assert draft["locale"] == "es" and draft["domain"] == "narration"
    assert tuple(draft["entries"]) == tuple(source)
    spanish = LocaleCatalog().require("es")
    for key, entry in draft["entries"].items():
        assert entry["status"] == "draft"
        for field in ("version", "variables", "timing"):
            assert entry.get(field) == source[key].get(field)
        assert spanish.get(key) is None
    if name == "hplus-focus10":
        assert draft["entries"]["hplus.shared.focus10.count"]["text"] == "{count}"
        assert draft["entries"]["hplus.shared.focus10.enter"]["text"] == "Diez"
    if name == "hplus-focus11-open":
        assert draft["entries"]["hplus.shared.focus11.open"]["text"] == "Once"
    if name == "hplus-focus20":
        text = draft["entries"]["hplus.shared.focus20.enter"]["text"]
        count = text.split("Ahora voy a contar. ", 1)[1]
        assert " ".join(count.split()) == (
            "Diez. Once. Doce. Trece. Catorce. Quince. Dieciséis. Diecisiete. "
            "Dieciocho. Diecinueve. Veinte. Veinte."
        )
