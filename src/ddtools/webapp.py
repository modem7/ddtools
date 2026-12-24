"""What the web page calls: D&D Beyond export PDFs in, documents out.

It runs in the player's browser. Only the header of each sheet (name, player, species,
class and level) goes into a document, so no player's private text can reach another's.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

from ddtools import workbook
from ddtools.config import Character
from ddtools.sheetpdf import Sheet, read_sheet
from ddtools.workbook_fields import field_key

PLAIN = str.maketrans("‘’“”–—", "''\"\"--")


def summary(data: bytes, filename: str) -> dict:
    """What the page lists for an uploaded sheet. Raises ``NotASheet``."""
    sheet = read_sheet(BytesIO(data), filename)
    return {
        "name": sheet.name,
        "species": sheet.species,
        "classes": sheet.classes,
        "level": sheet.level,
    }


def _line(text: str) -> str:
    return " ".join(text.split())


def _known(sheet: Sheet) -> str:
    """ "Species, classes", without what the sheet leaves blank."""
    return ", ".join(part for part in (_line(sheet.species), _line(sheet.classes)) if part)


def _drawable(text: str) -> str:
    """``text`` as reportlab can draw it in a form box: it fails outside Latin-1."""
    out = []
    for char in text.translate(PLAIN):
        if ord(char) > 255:
            plain = unicodedata.normalize("NFKD", char).encode("latin-1", "ignore")
            char = plain.decode("latin-1") or "?"
        out.append(char)
    return "".join(out)


def _put_back(pdf: Path, values: dict[str, str]) -> None:
    """Set the boxes named in ``values`` to their real text, and have the viewer redraw
    them."""
    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf.read_bytes())))
    for page in writer.pages:
        for reference in page.get("/Annots") or []:
            widget = reference.get_object()
            value = values.get(str(widget.get("/T")))
            if value is None:
                continue
            widget[NameObject("/V")] = widget[NameObject("/DV")] = TextStringObject(value)
            if len(value) > 100:
                widget.pop(NameObject("/MaxLen"), None)
    writer.set_need_appearances_writer(True)
    writer.write(pdf)


def _file_name(sheets: list[Sheet], index: int) -> str:
    """``<name>_Workbook.pdf``, numbered where an earlier sheet already has that name."""
    used: set[str] = set()
    stem = ""
    for sheet in sheets[: index + 1]:
        slug = re.sub(r"[^\w-]+", "_", sheet.name)[:60].strip("_") or "Character"
        stem, n = slug, 1
        while stem.casefold() in used:
            n += 1
            stem = f"{slug}_{n}"
        used.add(stem.casefold())
    return f"{stem}_Workbook.pdf"


def workbook_pdf(
    sheets: list[Sheet], index: int, options: dict[str, str], today: date, out_dir: Path
) -> Path:
    """The party workbook for ``sheets[index]``; the other sheets are the teammates.

    ``options`` may hold ``campaign_line``, ``not_allowed`` and ``battlefield``; a blank
    one is left out.
    """
    own = sheets[index]
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chosen = {
        key: _line(options[key])
        for key in ("campaign_line", "not_allowed", "battlefield")
        if _line(options.get(key, ""))
    }
    party = [
        {"name": _line(s.name), "summary": _known(s)} for i, s in enumerate(sheets) if i != index
    ]
    ch = Character(
        dir=out_dir,
        name=_line(own.name),
        status="active",
        level=own.level,
        updated=today,
        dndbeyond_id=None,
        class_summary=own.classes,
        campaign={"party": party, "workbook": chosen},
        documents=[],
        party_summary=_known(own),
    )
    prefill = {
        workbook.NAME_LABEL: ch.name,
        workbook.PLAYER_LABEL: _line(own.player),
        workbook.CLASS_LABEL: ch.party_summary,
    }
    drawn = {label: _drawable(value) for label, value in prefill.items()}
    out = out_dir / _file_name(sheets, index)
    workbook.write_workbook(ch, out, attach=True, prefill=drawn)
    changed = {field_key(1, label): v for label, v in prefill.items() if drawn[label] != v}
    if changed:
        _put_back(out, changed)
    return out
