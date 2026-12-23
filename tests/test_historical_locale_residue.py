"""Unique historical locale regressions retained after consolidated source review."""

import hashlib
import io
from pathlib import Path

import pytest
from ocf_tools import artwork
from ocf_tools.complete_text_preview import preview_complete_text
from ocf_tools.paths import REPO_ROOT
from ocf_tools.shared_text_preview import _preview_shared, preview_shared
from ocf_tools.utils import OCFError


def test_same_revision_english_prose_edit_is_not_translation_provenance(tmp_path):
    name = "relaxation-long-002.yaml"
    revision = "OCF-SHARED-SESSION-003"
    stock = REPO_ROOT / "locales"
    en, es = tmp_path / "locales/en-US", tmp_path / "locales/es"
    en.mkdir(parents=True)
    es.mkdir(parents=True)
    for relative in ("en-US/manifest.yaml", f"en-US/{name}", f"es/{name}"):
        (tmp_path / "locales" / relative).write_bytes((stock / relative).read_bytes())

    first = preview_shared("es", name, revision=revision, root=tmp_path)
    original = en / name
    wording = original.read_text(encoding="utf-8")
    old = "You can close your eyes or let your gaze rest softly."
    assert old in wording
    original.write_text(wording.replace(old, "Keep your gaze gently lowered."), encoding="utf-8")
    second = preview_shared("es", name, revision=revision, root=tmp_path)

    assert first["entries"] == second["entries"]
    assert first["source"]["sha256"] == second["source"]["sha256"]
    assert first["source"]["comparison_sha256"] != second["source"]["comparison_sha256"]
    assert (
        second["source"]["comparison_sha256"] == hashlib.sha256(original.read_bytes()).hexdigest()
    )
    assert first["source"]["revision"] == second["source"]["revision"] == revision
    assert first["source"]["translation_source_verified"] is False
    assert second["source"]["translation_source_verified"] is False


@pytest.mark.parametrize(
    ("locale", "numbers"),
    [
        ("es", "Uno Dos Tres Cuatro Cinco Seis Siete Ocho Nueve Diez"),
        ("pt-BR", "Um Dois Três Quatro Cinco Seis Sete Oito Nove Dez"),
    ],
)
def test_native_preview_unnumbered_preparation_and_exact_count(locale, numbers):
    template = "OCF-TPL-SESSION-HPLUS-LOCKED-008"
    result = preview_complete_text(locale, "OCF-BOD-010", template=template)
    assert result["template"]["id"] == template
    assert len(result["events"]) == 43
    prefix = result["events"][:17]
    assert [item["section"] for item in prefix] == [
        "function-opener",
        "body-comfort",
        "transmutation-box",
        "transmutation-box",
        "transmutation-box",
        *(["relaxation"] * 11),
        "focus-ten",
    ]
    assert all(item["key"].startswith("hplus.shared.settling.") for item in prefix[5:16])
    count = result["events"][17:27]
    assert [row["text"].splitlines()[0] for row in count] == [
        number + "." for number in numbers.split()
    ]
    assert all(row["source"] == "relaxation-short-001.yaml" for row in count)
    assert result["events"][27]["id"] == "focus-ten.ready"
    assert all("{{" not in row["text"] for row in result["events"])
    assert result["official_audio_available"] is result["production_authorized"] is False


@pytest.mark.parametrize("locale", ["es", "pt-BR"])
def test_private_plan_selection_never_resolves_unselected_external_cue(locale):
    name = "ordered-preparation-001.yaml"
    with pytest.raises(OCFError, match="symbolic cues are not available"):
        preview_shared(locale, name)
    selected = ("hplus.shared.focus10.approach",)
    result = _preview_shared(locale, name, selected_keys=selected)
    assert [item["key"] for item in result["entries"]] == list(selected)
    assert result["source"]["selected_keys"] == list(selected)
    assert result["production_authorized"] is result["official_audio_available"] is False
    with pytest.raises(OCFError, match="belong to the exact source"):
        _preview_shared(locale, name, selected_keys=("missing",))
    with pytest.raises(OCFError, match="symbolic cues are not available"):
        _preview_shared(locale, name, selected_keys=("hplus.shared.settling.brief",))


def _spanish_font(path):
    """Temporary font with real outlines for the accents exercised by tests."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    raw, _ = artwork._font_assets("pillow-aileron")
    font = TTFont(io.BytesIO(raw))
    units = font["head"].unitsPerEm
    for base, accent, mark in (
        ("E", "É", ((0.30, 0.03), (0.45, 0.18), (0.55, 0.18), (0.38, 0.03))),
        (
            "n",
            "ñ",
            (
                (0.10, 0.04),
                (0.23, 0.14),
                (0.38, 0.14),
                (0.49, 0.08),
                (0.56, 0.14),
                (0.60, 0.10),
                (0.50, 0.02),
                (0.37, 0.02),
                (0.23, 0.08),
                (0.14, 0.01),
            ),
        ),
    ):
        name = font.getBestCmap()[ord(base)]
        pen = TTGlyphPen(font.getGlyphSet())
        font.getGlyphSet()[name].draw(pen)
        top = font["glyf"][name].yMax
        points = [(round(x * units), top + round(y * units)) for x, y in mark]
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
        new_name = f"fixtureU{ord(accent):04X}"
        font["glyf"][new_name] = pen.glyph()
        font["hmtx"][new_name] = font["hmtx"][name]
        order = font.getGlyphOrder()
        font.setGlyphOrder(order if new_name in order else [*order, new_name])
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[ord(accent)] = new_name
    font.save(path)
    font.close()
    return str(path)


def test_spanish_draft_cover_with_real_glyphs_stays_unapproved(tmp_path, monkeypatch):
    pytest.importorskip("PIL")
    pytest.importorskip("fontTools")
    monkeypatch.setenv("OCF_WORK_DIR", str(tmp_path / "work"))
    font = _spanish_font(tmp_path / "spanish-font.ttf")
    kwargs = {
        "locale": "es",
        "resolution": 800,
        "strict_locale": False,
        "overrides": {"font": font},
    }
    preview = artwork.generate_cover("OCF-SLP-005", **kwargs, dry_run=True)
    assert preview["dry_run"] is True
    assert preview["review_status"] == "candidate"
    assert preview["human_approval"] is None
    assert not Path(preview["path"]).exists()
    report = artwork.generate_cover("OCF-SLP-005", **kwargs)
    assert report["review_status"] == "candidate"
    assert preview["fingerprint"] == report["fingerprint"]
    assert report["settings"]["title"] == "Dormir con facilidad"
    assert report["settings"]["function_content"]["locale"] == "es"
    assert (
        report["settings"]["function_content"]["primary"]["display_cue"] == "Activa el sueño sereno"
    )
    assert report["human_approval"] is None
    assert Path(report["path"]).is_file()
