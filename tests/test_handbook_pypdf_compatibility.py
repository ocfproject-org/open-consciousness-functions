"""Exercise actual ReportLab TOC extraction with each supported reader."""

import hashlib
from io import BytesIO

import pytest
from ocf_tools import listening_guides
from ocf_tools.utils import OCFError
from pypdf import PdfReader, PdfWriter, __version__
from pypdf.generic import ArrayObject, NameObject


@pytest.mark.integration
def test_positioned_handbook_toc_is_independent_of_plain_extraction():
    documents = {
        "listening-guide.md": "# General Listening Guide\n\nSynthetic listening text.\n",
        "cue-reference.md": "# Cue reference\n\nSynthetic reference text.\n",
    }
    data, page_map = listening_guides.complete_pdf_bytes([], documents)
    reader = PdfReader(BytesIO(data), strict=True)
    print(f"pypdf={__version__} sha256={hashlib.sha256(data).hexdigest()}")
    print(f"plain TOC: {reader.pages[1].extract_text()!r}")
    rows = {}

    def collect(text, cm, tm, font, size):
        if text.strip():
            rows.setdefault(round(cm[5] + tm[5], 2), []).append(text.strip())

    reader.pages[1].extract_text(visitor_text=collect)
    print(f"positioned TOC: {rows!r}")
    titles = {"Cue reference"}
    assert listening_guides.validate_handbook(
        data, [], page_map, reference_titles=titles
    )["toc_links"] == 4

    # Replace the second link rectangle with a duplicate of the first; do not
    # allow a total count of four links to conceal a missing distinct link.
    writer = PdfWriter(clone_from=reader)
    annotations = writer.pages[1]["/Annots"]
    annotations[1].get_object()[NameObject("/Rect")] = ArrayObject(
        annotations[0].get_object()["/Rect"]
    )
    stream = BytesIO()
    writer.write(stream)
    with pytest.raises(OCFError, match="Duplicate handbook TOC link"):
        listening_guides.validate_handbook(
            stream.getvalue(), [], page_map, reference_titles=titles
        )
