# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""What the web page calls: D&D Beyond export PDFs in, documents out.

It runs in the player's browser. A workbook takes only the header of each sheet (name,
player, species, class and level). A cheat sheet takes its own character's header, game
numbers, defences and names, and nothing else's. So no player's private text can reach another's.
"""

from __future__ import annotations

import re
import unicodedata
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

from ddtools import cheatsheet, workbook
from ddtools.config import Character
from ddtools.sheetpdf import Sheet, read_sheet
from ddtools.sheetpdf import one_line as _line
from ddtools.sheetpdf import short as _short
from ddtools.workbook_fields import field_key

PLAIN = str.maketrans("‘’“”–—", "''\"\"--")


# The most characters of each value that goes onto the page. A table row and the prompt
# block cannot split across pages, so a very long value would stop the build. The prefilled
# boxes keep the whole value.
NAME_LIMIT = SPECIES_LIMIT = 60
CLASSES_LIMIT = 100
OPTION_LIMITS = {"campaign_line": 200, "not_allowed": 600, "battlefield": 200}


def summary(data: bytes, filename: str) -> dict:
    """What the page lists for an uploaded sheet. Raises ``NotASheet``."""
    sheet = read_sheet(BytesIO(data), filename)
    return {
        "name": sheet.name,
        "species": sheet.species,
        "classes": sheet.classes,
        "level": sheet.level,
    }


def _known(species: str, classes: str) -> str:
    """ "Species, classes", without what the sheet leaves blank."""
    return ", ".join(part for part in (species, classes) if part)


def _shown(sheet: Sheet) -> str:
    """What the page says about a character."""
    return _known(_short(sheet.species, SPECIES_LIMIT), _short(sheet.classes, CLASSES_LIMIT))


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
    writer.set_need_appearances_writer(True)
    writer.write(pdf)


def _file_name(sheets: list[Sheet], index: int, document: str = "Workbook") -> str:
    """``<name>_<document>.pdf``, numbered where an earlier sheet already has that name."""
    used: set[str] = set()
    stem = ""
    for sheet in sheets[: index + 1]:
        slug = re.sub(r"[^\w-]+", "_", sheet.name)[:60].strip("_") or "Character"
        stem, n = slug, 1
        while stem.casefold() in used:
            n += 1
            stem = f"{slug}_{n}"
        used.add(stem.casefold())
    return f"{stem}_{document}.pdf"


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
        key: _short(options[key], limit)
        for key, limit in OPTION_LIMITS.items()
        if _line(options.get(key, ""))
    }
    party = [
        {"name": _short(s.name, NAME_LIMIT), "summary": _shown(s)}
        for i, s in enumerate(sheets)
        if i != index
    ]
    ch = Character(
        dir=out_dir,
        name=_short(own.name, NAME_LIMIT),
        status="active",
        level=own.level,
        updated=today,
        dndbeyond_id=None,
        class_summary=own.classes,
        campaign={"party": party, "workbook": chosen},
        documents=[],
        party_summary=_shown(own),
    )
    prefill = {
        workbook.NAME_LABEL: _line(own.name),
        workbook.PLAYER_LABEL: _line(own.player),
        workbook.CLASS_LABEL: _known(_line(own.species), _line(own.classes)),
    }
    drawn = {label: _drawable(value) for label, value in prefill.items()}
    out = out_dir / _file_name(sheets, index)
    workbook.write_workbook(ch, out, attach=True, prefill=drawn)
    changed = {field_key(1, label): v for label, v in prefill.items() if drawn[label] != v}
    if changed:
        _put_back(out, changed)
    return out


def cheat_sheet_pdf(sheets: list[Sheet], index: int, out_dir: Path) -> Path:
    """The cheat sheet for ``sheets[index]``, from that sheet alone."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / _file_name(sheets, index, "Cheat_Sheet")
    cheatsheet.write_cheat_sheet(sheets[index], out)
    return out


def party_zip(sheets: list[Sheet], options: dict[str, str], today: date, out_dir: Path) -> Path:
    """Every character's workbook and cheat sheet, in one zip."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "ddsheets.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for index in range(len(sheets)):
            for pdf in (
                workbook_pdf(sheets, index, options, today, out_dir),
                cheat_sheet_pdf(sheets, index, out_dir),
            ):
                archive.write(pdf, pdf.name)
    return out
