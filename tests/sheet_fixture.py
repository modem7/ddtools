# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""A made-up D&D Beyond export, with the real export's field names.

Like the real one, it keeps its widgets on each page's annotations and has no /AcroForm.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject
from reportlab.pdfgen.canvas import Canvas

MADE_UP = {
    "CharacterName": "Ash Vale",
    "CLASS  LEVEL": "Fighter 3",
    "PLAYER NAME": "Sam",
    "RACE": "Human",
}
# Made-up text in every field that must never be copied anywhere.
PRIVATE = (
    "AlliesOrganizations",
    "AdditionalNotes1",
    "AdditionalNotes2",
    "Backstory",
    "PersonalityTraits ",
    "Ideals",
    "Bonds",
    "Flaws",
    "Appearance",
)
ACTIONS = """=== ACTIONS ===
Standard Actions
     Attack, Magic, Dash

Second Wind • 1 / Short Rest
     PROSE you regain hit points.

=== BONUS ACTIONS ===
Nimble Step
     PROSE you move a little.
PROSE unindented tail that is still only text.

=== REACTIONS ===
Parry Stance • 2 / Long Rest
     PROSE when something happens.

=== SPECIAL ===
Old Grudge"""
FEATURES = """=== FIGHTER FEATURES ===

* Fighting Style • PHB 72
PROSE you adopt a style.

   | Archery • PHB 72
PROSE you gain a bonus.

   | 1 / Short Rest • 1 Bonus Action

   | The Iron Path

   | Special

=== FEATS ===

* Table Joke •
PROSE homebrew wording."""
# The spell fields are in the export's order: each header comes before its rows.
STATS = {
    "BACKGROUND": "Sailor",
    "STR": "16",
    "STRmod": "+3",
    "DEX": "14",
    "DEXmod ": "+2",
    "CHA": "8",
    "CHamod": "-1",
    "ST Strength": "+5",
    "StrProf": "•",
    "Athletics": "+5",
    "AthleticsProf": "P",
    "Stealth ": "+2",
    "Passive1": "13",
    "Passive2": "11",
    "Passive3": "10",
    "Init": "+2",
    "AC": "18",
    "ProfBonus": "+2",
    "Speed": "30 ft. (Walking)",
    "MaxHP": "28",
    "Total": "3d10",
    "Defenses": "Resistances - Cold",
    "SaveModifiers": "Advantage against being charmed",
    "Wpn Name": "Longsword",
    "Wpn1 AtkBonus": "+5",
    "Wpn1 Damage": "1d8+3 Slashing",
    "Wpn Notes 1": "PROSE weapon note",
    "Wpn Name 2": "Sling",
    "Wpn2 AtkBonus ": "+4",
    "Wpn2 Damage ": "1d4+2 Bludgeoning",
    "Actions1": ACTIONS,
    "Actions2": "PROSE carried over from the first box.",
    "FeaturesTraits1": FEATURES,
    "Eq Name0": "Rope",
    "Eq Qty0": "2",
    "Eq Name1": "Lucky Charm",
    "Eq Qty1": "1",
    "Attuned Name1": "Lucky Charm",
    "GP": "42",
    "SP": "7",
    "spellCastingClass0": "Wizard",
    "spellSaveDC0": "12",
    "spellAtkBonus0": "+4",
    "spellHeader0": "=== CANTRIPS ===",
    "spellSlotHeader0": "(At Will)",
    "spellName0": "Spark",
    "spellPrepared0": "O",
    "spellSource0": "Wizard",
    "spellSaveHit0": "+4",
    "spellCastingTime0": "1A",
    "spellRange0": "60 ft.",
    "spellDuration0": "Instantaneous",
    "spellNotes0": "PROSE spell note",
    "spellHeader1": "=== 1st LEVEL ===",
    "spellSlotHeader1": "2 Slots OO",
    "spellName1": "Ward",
    "spellPrepared1": "P",
    "spellSource1": "Wizard",
    "spellSaveHit1": "--",
    "spellCastingTime1": "1R",
    "spellRange1": "Self",
    "spellDuration1": "Concentration, up to 1 minute",
    "spellName2": "Quick Mend",
    "spellCastingTime2": "1BA",
    "ShieldTick": "/Off",
    "InspirationTick": "/Yes",
}
PER_PAGE = 2  # so that even the four header fields span two pages


def make_sheet(path: Path, **fields: str) -> Path:
    """Write a sheet to `path`. `fields` add to or replace the made-up header fields."""
    values = list({**MADE_UP, **fields}.items())
    drawn = BytesIO()
    canvas = Canvas(drawn)
    for start in range(0, len(values), PER_PAGE):
        for row, (name, _) in enumerate(values[start : start + PER_PAGE]):
            canvas.acroForm.textfield(
                name=name, value="", x=50, y=750 - 40 * row, width=300, maxlen=0
            )
        canvas.showPage()
    canvas.save()

    writer = PdfWriter(clone_from=PdfReader(drawn))
    del writer.root_object["/AcroForm"]
    # Set after drawing: reportlab cannot draw a value outside Latin-1.
    wanted = dict(values)
    for page in writer.pages:
        for reference in page.get("/Annots") or []:
            widget = reference.get_object()
            text = wanted[str(widget["/T"])]
            # A leading slash is a tick box's state, which the export stores as a name.
            value = NameObject(text) if text.startswith("/") else TextStringObject(text)
            widget[NameObject("/V")] = value
    writer.write(path)
    return path
