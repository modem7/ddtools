# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""Read a character from the PDF that D&D Beyond's "Export to PDF" makes.

The export keeps its form widgets on each page's annotations and has no /AcroForm, so
pypdf's `get_fields()` returns nothing. This walks the annotations instead.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from pypdf import PdfReader

from ddtools.config import PathLike
from ddtools.errors import DdtoolsError


class NotASheet(DdtoolsError):
    """A file that is not a D&D Beyond export, or cannot be read as one."""


@dataclass(frozen=True)
class Sheet:
    name: str
    player: str
    species: str
    classes: str
    level: int
    # Every filled field, by its name exactly as written. It holds the player's private
    # text, so it is left out of the repr (logs, tracebacks).
    fields: dict[str, str] = field(repr=False)


def one_line(text: str) -> str:
    return " ".join(text.split())


def short(text: str, limit: int) -> str:
    """``text`` on one line, cut to ``limit`` characters with "…" to show it was."""
    text = one_line(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _widget_values(reader: PdfReader) -> dict[str, str]:
    values: dict[str, str] = {}
    for page in reader.pages:
        for reference in page.get("/Annots") or []:
            widget = reference.get_object()
            if widget.get("/Subtype") != "/Widget":
                continue
            name, value = widget.get("/T"), widget.get("/V")
            if name is None or value is None:
                continue
            text = str(value).strip()
            if text and text != "/Off":
                values.setdefault(str(name), text)
    return values


def read_sheet(source: PathLike | BinaryIO, filename: str) -> Sheet:
    """The character in an exported sheet. `filename` is only used in messages."""
    # Read it all first, so that a missing file stays an OSError and anything that goes
    # wrong after this is the file's contents.
    if isinstance(source, str | os.PathLike):
        data = Path(source).read_bytes()
    else:
        data = source.read()
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise NotASheet(f"{filename}: this PDF is password protected")
        fields = _widget_values(reader)
    except NotASheet:
        raise
    except Exception as err:  # a damaged PDF makes pypdf raise many kinds of error
        raise NotASheet(f"{filename}: this file cannot be read as a PDF") from err

    name = fields.get("CharacterName", "")
    classes = fields.get("CLASS  LEVEL", "")
    if not name or not classes:
        raise NotASheet(
            f"{filename}: not a D&D Beyond character sheet (no character name or class found)"
        )
    return Sheet(
        name=name,
        player=fields.get("PLAYER NAME", ""),
        species=fields.get("RACE", ""),
        classes=classes,
        level=sum(int(number) for number in re.findall(r"\d+", classes)),
        fields=fields,
    )
