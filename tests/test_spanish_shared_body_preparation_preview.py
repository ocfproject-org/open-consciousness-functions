"""Verify the complete Spanish body preparation scripts remain preview-only."""

import re

import pytest
import yaml
from ocf_tools.locale import LocaleCatalog
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_text_preview import preview_shared


@pytest.mark.parametrize(
    "name",
    ["hplus-body-comfort.yaml", "hplus-transmutation-box.yaml", "hplus-relaxation.yaml"],
)
def test_preview_preserves_shared_preparation_order_and_pacing(name):
    root = REPO_ROOT / "locales"
    original = yaml.safe_load((root / "en-US" / name).read_bytes())["entries"]
    draft = yaml.safe_load((root / "es" / name).read_bytes())
    preview = preview_shared("es", name)
    assert draft["locale"] == preview["locale"] == "es"
    assert preview["official_audio_available"] is preview["production_authorized"] is False
    assert [row["key"] for row in preview["entries"]] == list(original)
    spanish = LocaleCatalog().require("es")
    for key, row in draft["entries"].items():
        assert row["status"] == "draft"
        for field in ("version", "variables", "timing"):
            assert row.get(field) == original[key].get(field)
        assert spanish.get(key) is None

    script = "\n".join(row["text"] for row in preview["entries"])
    if name == "hplus-relaxation.yaml":
        numbers = "Uno Dos Tres Cuatro Cinco Seis Siete Ocho Nueve Diez".split()
        assert re.findall(r"^(" + "|".join(numbers) + r")\.$", script, re.M) == numbers
        assert script.count("Relájate. Suelta. Duerme.") == 9
    elif name == "hplus-transmutation-box.yaml":
        assert "por ahora" in preview["entries"][1]["text"]
        assert "puede quedarse allí mientras continúas" in preview["entries"][2]["text"]
