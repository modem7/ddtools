"""A made-up D&D Beyond export, with the real export's field names.

Like the real one, it keeps its widgets on each page's annotations and has no /AcroForm.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

MADE_UP = {
    "CharacterName": "Ash Vale",
    "CLASS  LEVEL": "Fighter 3",
    "PLAYER NAME": "Sam",
    "RACE": "Human",
}
PER_PAGE = 2  # so that even the four header fields span two pages


def make_sheet(path: Path, **fields: str) -> Path:
    """Write a sheet to `path`. `fields` add to or replace the made-up header fields."""
    values = list({**MADE_UP, **fields}.items())
    drawn = BytesIO()
    canvas = Canvas(drawn)
    for start in range(0, len(values), PER_PAGE):
        for row, (name, value) in enumerate(values[start : start + PER_PAGE]):
            canvas.acroForm.textfield(
                name=name, value=value, x=50, y=750 - 40 * row, width=300, maxlen=0
            )
        canvas.showPage()
    canvas.save()

    writer = PdfWriter(clone_from=PdfReader(drawn))
    del writer.root_object["/AcroForm"]
    writer.write(path)
    return path
