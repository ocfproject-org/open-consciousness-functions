"""Provisional Spanish closing text does not alter release narration."""

import re

import pytest
import yaml
from ocf_tools.locale import LocaleCatalog, LocalizationError, resolve_document
from ocf_tools.paths import REPO_ROOT


@pytest.mark.parametrize(
    "file_name",
    ["hplus-focus11-close.yaml", "hplus-waking-return.yaml"],
)
def test_spanish_shared_return_preserves_source_contract_without_registering(file_name):
    def load(locale):
        return yaml.safe_load((REPO_ROOT / "locales" / locale / file_name).read_bytes())

    english, draft = load("en-US"), load("es")
    assert draft["locale"] == "es" and draft["domain"] == "narration"
    assert list(draft["entries"]) == list(english["entries"])
    catalog = LocaleCatalog()
    pack = catalog.require("es")
    for key, entry in draft["entries"].items():
        source = english["entries"][key]
        assert entry["status"] == "draft"
        assert entry["version"] == source["version"]
        assert entry["timing"] == source["timing"]
        assert entry["text"] != source["text"]
        assert pack.get(key) is None
        timeline = {"timeline": [{"id": key, "narration_key": key}]}
        with pytest.raises(LocalizationError, match="required spoken narration"):
            resolve_document(timeline, "es", catalog=catalog, strict=True)
        assert (
            resolve_document(timeline, "en-US", catalog=catalog, strict=True)["timeline"][0]["text"]
            == source["text"]
        )


def test_shared_return_countdowns_are_intact():
    base = REPO_ROOT / "locales/es"
    waking = yaml.safe_load((base / "hplus-waking-return.yaml").read_bytes())
    text = waking["entries"]["hplus.shared.waking.begin"]["text"]
    count = re.findall(r"\b([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)\.", text)
    assert " ".join(count[count.index("Veinte") : count.index("Uno") + 1]) == (
        "Veinte Diecinueve Dieciocho Diecisiete Dieciséis Quince Catorce Trece Doce Once "
        "Diez Nueve Ocho Siete Seis Cinco Cuatro Tres Dos Uno"
    )
    close = yaml.safe_load((base / "hplus-focus11-close.yaml").read_bytes())
    assert close["entries"]["hplus.shared.focus11.close"]["text"].count("Diez.") == 4
