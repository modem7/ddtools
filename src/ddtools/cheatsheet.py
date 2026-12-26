# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""A cheat sheet built from one exported sheet, by code alone.

Only the fields named here are read, so a player's notes and backstory cannot reach the
page. Actions and features are listed by name: their rules wording stays on the sheet.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path
from xml.sax.saxutils import escape

from ddtools import pdfstyle as ps
from ddtools.sheetpdf import Sheet, one_line, short

# A table row cannot split across pages, so no cell may grow without limit.
NAME_LIMIT = 60
CELL_LIMIT = 80
LINE_LIMIT = 300
HEADING_STYLE = ps.ParagraphStyle(
    "cheat_h2", parent=ps.h2, fontSize=11.5, leading=14, spaceBefore=5, spaceAfter=2
)

ABILITIES = (
    ("Strength", "str"),
    ("Dexterity", "dex"),
    ("Constitution", "con"),
    ("Intelligence", "int"),
    ("Wisdom", "wis"),
    ("Charisma", "cha"),
)
SKILLS = (
    ("Acrobatics", "acrobatics"),
    ("Animal Handling", "animal"),
    ("Arcana", "arcana"),
    ("Athletics", "athletics"),
    ("Deception", "deception"),
    ("History", "history"),
    ("Insight", "insight"),
    ("Intimidation", "intimidation"),
    ("Investigation", "investigation"),
    ("Medicine", "medicine"),
    ("Nature", "nature"),
    ("Perception", "perception"),
    ("Performance", "performance"),
    ("Persuasion", "persuasion"),
    ("Religion", "religion"),
    ("Sleight of Hand", "sleightofhand"),
    ("Stealth", "stealth"),
    ("Survival", "survival"),
)
COINS = ("CP", "SP", "EP", "GP", "PP")
CASTING = {"1A": "Actions", "1BA": "Bonus actions", "1R": "Reactions"}
TURN_ORDER = ("Actions", "Bonus actions", "Reactions")
TIME_WORDS = {"1A": "Action", "1BA": "Bonus", "1R": "Reaction"}
# The export's proficiency letters, as marks, and what each mark means.
MARKS = {"P": "•", "E": "••", "H": "½"}
MARK_MEANINGS = {"•": "proficient", "••": "expertise", "½": "half"}

# The words a title may leave in lower case.
SMALL_WORDS = frozenset("a an and as at by for from in of on or per the to vs with".split())

HEADING = re.compile(r"^===\s*(.+?)\s*===$")
BOOK_PAGE = re.compile(r"^[A-Za-z][A-Za-z0-9'-]{0,15}( \d{1,4})?$")
# A "|" line under a feature that says how it is used, not what it is called.
USE_LINE = re.compile(r"^\d|^(Action|Bonus Action|Reaction|Special)$| / ")
# "Second Wind • 1 / Short Rest": only an entry's own line counts its uses.
USES = re.compile(r"•\s*\d+\s*/")


NULL_END = re.compile(r"(^|\s+)null$")

# A spell level: its name, its slots and its spells.
Level = tuple[str, str, list[dict[str, str]]]


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


def _fields(sheet: Sheet) -> dict[str, str]:
    """The sheet's fields by their names without the export's stray spaces and capitals."""
    out: dict[str, str] = {}
    for name, value in sheet.fields.items():
        out.setdefault(_key(name), value)
    return out


def _cell(text: str, limit: int = CELL_LIMIT) -> str:
    return escape(short(text, limit))


def _time(text: str) -> str:
    """A casting time as words: "1BA" is "Bonus", "10m" is "10 min"."""
    if found := re.fullmatch(r"(\d+)([mh])", text):
        return f"{found[1]} {'min' if found[2] == 'm' else 'hr'}"
    return TIME_WORDS.get(text, text)


def _heading(text: str) -> str:
    """A features heading, which the export writes in capitals. The species or class keeps
    its capitals; "features" and "species traits" do not take any."""
    words = text.lower().split()
    plain = 2 if words[-2:] == ["species", "traits"] else 1 if words[-1:] == ["features"] else 0
    named = len(words) - plain
    out = [
        word if i >= named or (i and word in SMALL_WORDS) else word.capitalize()
        for i, word in enumerate(words)
    ]
    return " ".join(out)


def _is_name(text: str) -> bool:
    """Whether a line reads as a title, not as a sentence or part of one."""
    words = text.split()
    return (
        bool(words)
        and len(text) <= NAME_LIMIT
        and len(words) <= 8
        and "|" not in text
        and text[-1] not in ".,:;!?"
        and text[0].isupper()
        and all(not w[0].islower() or w in SMALL_WORDS for w in words)
    )


def _actions(text: str) -> dict[str, list[str]]:
    """Entry names under each of the sheet's action headings.

    A name is an unindented line that follows a heading or a blank line, comes before an
    indented one, or counts its uses. Anything else is description, and is left out.
    """
    out: dict[str, list[str]] = {}
    group = ""
    fresh = False
    lines = text.splitlines()
    for raw, after in zip(lines, [*lines[1:], ""], strict=False):
        line = raw.strip()
        if not line:
            fresh = True
            continue
        if found := HEADING.match(line):
            group = found[1].capitalize()
            fresh = True
            continue
        indented = raw[0].isspace()
        # An entry that starts the next box has lost the blank line before it.
        described = after[:1].isspace() and bool(after.strip())
        if group and not indented and (fresh or described or USES.search(line)):
            name = line.split("•")[0].strip()
            if name != "Standard Actions" and _is_name(name):
                out.setdefault(group, []).append(name)
        fresh = False
    return out


def _features(text: str) -> dict[str, list[str]]:
    """Feature names, with their book page where there is one, under each heading."""
    out: dict[str, list[str]] = {}
    group = "Features"
    for raw in text.splitlines():
        line = raw.strip()
        if found := HEADING.match(line):
            group = _heading(found[1])
            continue
        starred = line.startswith("* ") and "•" in line
        if not starred and not line.startswith("|"):
            continue
        name, _, source = line.lstrip("*| ").partition("•")
        name, source = name.strip(), source.strip()
        if not starred and USE_LINE.search(name):
            continue
        if not _is_name(name):
            continue
        entry = f"{name} ({source})" if BOOK_PAGE.match(source) else name
        out.setdefault(group, []).append(entry)
    return out


def _spells(sheet: Sheet, fields: dict[str, str]) -> list[Level]:
    """``(level heading, slots, spells)`` in the sheet's order. A heading covers the rows
    after it."""
    levels: list[Level] = []
    for name in sheet.fields:
        key = _key(name)
        if found := re.fullmatch(r"spellheader(\d+)", key):
            text = fields[key].strip("= ")
            text = "Cantrips" if text == "CANTRIPS" else text.replace("LEVEL", "level")
            slots = fields.get(f"spellslotheader{found[1]}", "")
            # Cantrips have "(At Will)" where the other levels have their slots.
            levels.append((text, "" if slots.startswith("(") else slots, []))
        elif found := re.fullmatch(r"spellname(\d+)", key):
            if not levels:
                levels.append(("Spells", "", []))
            row = {
                column: fields.get(f"spell{column}{found[1]}", "")
                for column in (
                    "prepared",
                    "castingtime",
                    "range",
                    "savehit",
                    "duration",
                    "source",
                    "page",
                )
            }
            row["name"] = fields[key]
            # The export writes "120 ft./30 ft. null" where it has no second unit.
            row["range"] = NULL_END.sub("", row["range"])
            # Two editions differ at least in their page; only a whole repeat is left out.
            if row not in levels[-1][2]:
                levels[-1][2].append(row)
    return levels


def _numbered(fields: dict[str, str], pattern: str) -> list[tuple[int, str]]:
    """``(number, value)`` for every field whose name matches ``pattern``, by number."""
    found = []
    for name, value in fields.items():
        if match := re.fullmatch(pattern, name):
            found.append((int(match[1] or 1), value))
    return sorted(found)


def _table(rows: Sequence[Sequence[str]], widths: Sequence[float], header: bool = True) -> ps.Table:
    """``pdfstyle.table`` with tighter rows, to keep the sheet short."""
    out = ps.table(rows, widths, header=header)
    out.setStyle(ps.TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1.5),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))  # fmt: skip
    return out


def _section(title: str, *flowables: ps.Flowable) -> list[ps.Flowable]:
    return [ps.P(title, HEADING_STYLE), *flowables] if flowables else []


def _names(label: str, names: Sequence[str]) -> ps.Paragraph:
    listed = ", ".join(_cell(n) for n in dict.fromkeys(names))
    return ps.P(f"<b>{escape(label)}:</b> {listed}", ps.body)


def _grid(fields: dict[str, str], levels: list[Level]) -> list[ps.Flowable]:
    pairs = [
        (label, fields.get(key, ""))
        for label, key in (
            ("AC", "ac"),
            ("HP", "maxhp"),
            ("Initiative", "init"),
            ("Proficiency", "profbonus"),
            ("Hit dice", "total"),
        )
    ]
    for label, prefix in (("Spell save DC", "spellsavedc"), ("Spell attack", "spellatkbonus")):
        values = [v for _, v in _numbered(fields, prefix + r"(\d+)")]
        pairs.append((label, ", ".join(values)))
    if any(label.startswith("Spell") and value for label, value in pairs):
        casters = [v for _, v in _numbered(fields, r"spellcastingclass(\d+)")]
        pairs.append(("Spellcasting", ", ".join(casters)))
    for label, key in (
        ("Passive Perception", "passive1"),
        ("Passive Insight", "passive2"),
        ("Passive Investigation", "passive3"),
    ):
        pairs.append((label, fields.get(key, "")))

    cells = [[f"<b>{_cell(k)}</b>", _cell(v)] for k, v in pairs if v]
    out: list[ps.Flowable] = []
    if cells:
        cells += [["", ""]] * (-len(cells) % 3)
        rows = [sum(cells[i : i + 3], []) for i in range(0, len(cells), 3)]
        out.append(_table(rows, [29, 22, 29, 22, 29, 39], header=False))
    slots = " · ".join(f"{level} {count}" for level, count, _ in levels if count)
    for label, value in (("Speed", fields.get("speed", "")), ("Spell slots", slots)):
        if value:
            out.append(ps.P(f"<b>{label}</b> {_cell(value, LINE_LIMIT)}"))
    return out


def _abilities(fields: dict[str, str]) -> list[ps.Flowable]:
    out: list[ps.Flowable] = []
    rows = []
    for label, suffix in (("Score", ""), ("Modifier", "mod")):
        rows.append([label, *(fields.get(f"{key}{suffix}", "") for _, key in ABILITIES)])
    saves = []
    for label, key in ABILITIES:
        marker = fields.get(f"{key}prof", "")
        saves.append(
            f"{fields.get(f'st {label.casefold()}', '')} {MARKS.get(marker, marker)}".strip()
        )
    rows.append(["Save", *saves])
    rows = [[row[0], *map(_cell, row[1:])] for row in rows if any(row[1:])]
    if rows:
        head = ["", *(label for label, _ in ABILITIES)]
        out.append(_table([head, *rows], [17, *[25.5] * 6]))

    skills = []
    used = {MARKS.get(fields.get(f"{key}prof", ""), "") for _, key in ABILITIES}
    for label, key in SKILLS:
        if value := fields.get(key, ""):
            marker = fields.get(f"{key}prof", "")
            marker = MARKS.get(marker, marker)
            used.add(marker)
            skills.append(_cell(f"{marker} {label} {value}"))
    if skills:
        down = -(-len(skills) // 3)
        skills += [""] * (down * 3 - len(skills))
        rows = [[skills[r], skills[r + down], skills[r + 2 * down]] for r in range(down)]
        out += [ps.Spacer(1, 4), _table(rows, [56.6] * 3, header=False)]
    key_line = [f"{mark} {meaning}" for mark, meaning in MARK_MEANINGS.items() if mark in used]
    if key_line and out:
        out.append(ps.P("   ".join(key_line), ps.small))
    return _section("Abilities and skills", *out)


def _defences(fields: dict[str, str]) -> list[ps.Flowable]:
    lines = [
        ps.P(_cell(line, LINE_LIMIT))
        for key in ("defenses", "savemodifiers")
        for line in fields.get(key, "").splitlines()
        if line.strip()
    ]
    return _section("Defences", *lines)


def _turn(fields: dict[str, str], levels: list[Level]) -> list[ps.Flowable]:
    out: list[ps.Flowable] = []
    attacks = []
    for name, value in _numbered(fields, r"wpn name ?(\d*)"):
        attacks.append(
            [
                _cell(value, NAME_LIMIT),
                _cell(fields.get(f"wpn{name} atkbonus", "")),
                _cell(fields.get(f"wpn{name} damage", "")),
            ]
        )
    if attacks:
        out.append(_table([["Attack", "To hit", "Damage"], *attacks], [70, 30, 70]))
        out.append(ps.Spacer(1, 4))

    groups: dict[str, list[str]] = {}
    rows = [spell for _, _, spells in levels for spell in spells]
    split = _editions_that_differ(rows)
    for spell in rows:
        if group := CASTING.get(spell["castingtime"]):
            label = spell["name"]
            if _key(label) in split and (book := _book(spell["page"])):
                label = f"{label} ({book})"
            groups.setdefault(group, []).append(label)
    text = "\n".join(value for _, value in _numbered(fields, r"actions(\d+)"))
    for group, names in _actions(text).items():
        groups.setdefault(group, []).extend(names)
    order = [g for g in TURN_ORDER if g in groups] + [g for g in groups if g not in TURN_ORDER]
    out += [_names(group, groups[group]) for group in order]
    return _section("On your turn", *out)


def _book(page: str) -> str:
    """The book in a page reference: "PHB-2024 245" is "PHB-2024"."""
    return re.sub(r"\s*\d+$", "", page)


def _editions_that_differ(rows: Sequence[dict[str, str]]) -> set[str]:
    """Spells that two books give different casting times: their names need the book."""
    books: dict[str, set[str]] = {}
    times: dict[str, set[str]] = {}
    for spell in rows:
        books.setdefault(_key(spell["name"]), set()).add(_book(spell["page"]))
        times.setdefault(_key(spell["name"]), set()).add(spell["castingtime"])
    return {name for name in books if len(books[name]) > 1 and len(times[name]) > 1}


def _spell_row(spell: dict[str, str]) -> list[str]:
    duration = spell["duration"]
    concentration = duration.startswith("Concentration")
    if concentration:
        duration = duration.removeprefix("Concentration").lstrip(", ").removeprefix("up to ")
    prepared = {"O": "yes", "P": "always"}.get(spell["prepared"], spell["prepared"])
    # "Clockwork Magic (Always Prepared)": the prepared column already says so.
    source = spell["source"].removesuffix("(Always Prepared)")
    return [
        _cell(prepared, 10),
        _cell(spell["name"], NAME_LIMIT),
        _cell(_time(spell["castingtime"]), 20),
        _cell(spell["range"], 30),
        _cell(spell["savehit"], 20),
        _cell(duration, 30),
        "yes" if concentration else "",
        _cell(source, 40),
        _cell(spell["page"], 20),
    ]


def _spell_table(levels: list[Level]) -> list[ps.Flowable]:
    """One table, with a row across it where each level starts."""
    rows = [
        ["Prepared", "Spell", "Time", "Range", "Hit / save", "Duration", "Conc.", "Source", "Page"]
    ]
    headings = []
    for level, _, spells in levels:
        if not spells:
            continue
        headings.append(len(rows))
        rows.append([f"<b>{_cell(level)}</b>", *[""] * 8])
        rows += [_spell_row(spell) for spell in spells]
    if not headings:
        return []
    table = _table(rows, [18, 27, 16, 17, 14, 24, 12, 18, 24])
    # Nine columns: less padding, so that "PHB-2024 245" keeps to one line.
    table.setStyle(
        ps.TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)])
    )
    for row in headings:
        table.setStyle(
            ps.TableStyle(
                [
                    ("SPAN", (0, row), (-1, row)),
                    # So that a level's name is never left at the foot of a page.
                    ("NOSPLIT", (0, row), (-1, row + 1)),
                ]
            )
        )
    return _section("Spells by level", table)


def _items(fields: dict[str, str]) -> list[ps.Flowable]:
    """Items run on as a list: a table of them would fill a page by itself."""
    attuned = [v for _, v in _numbered(fields, r"attuned name ?(\d+)")]
    items, carried = [], set()
    for number, name in _numbered(fields, r"eq name ?(\d+)"):
        carried.add(name)
        quantity = fields.get(f"eq qty{number}", "")
        entry = _cell(name)
        if quantity not in ("", "1"):
            entry += f" × {_cell(quantity, 10)}"
        items.append(entry + (" (attuned)" if name in attuned else ""))
    items += [f"{_cell(name)} (attuned)" for name in attuned if name not in carried]
    out: list[ps.Flowable] = []
    if items:
        out.append(ps.P(" · ".join(items)))
    coins = [
        f"{fields[c.casefold()]} {c}"
        for c in COINS
        if fields.get(c.casefold(), "0") not in ("0", "")
    ]
    if coins:
        out.append(ps.P("<b>Coins:</b> " + _cell(", ".join(coins), LINE_LIMIT)))
    return _section("Items and coins", *out)


def write_cheat_sheet(sheet: Sheet, path: Path) -> None:
    """Write ``sheet``'s cheat sheet to ``path``. A section with nothing in it is left out."""
    fields = _fields(sheet)
    levels = _spells(sheet, fields)
    who = [short(sheet.species, NAME_LIMIT), short(sheet.classes, CELL_LIMIT)]
    who.append(short(fields.get("background", ""), NAME_LIMIT))
    story: list[ps.Flowable] = [
        ps.P(_cell(sheet.name, NAME_LIMIT), ps.title),
        ps.P(escape(", ".join(part for part in who if part)), ps.sub),
        *_grid(fields, levels),
        *_abilities(fields),
        *_defences(fields),
        *_turn(fields, levels),
        *_spell_table(levels),
    ]
    text = "\n".join(value for _, value in _numbered(fields, r"featurestraits(\d+)"))
    story += _section("Features", *[_names(group, n) for group, n in _features(text).items()])
    story += _items(fields)
    label = f"{short(one_line(sheet.name), NAME_LIMIT)}: cheat sheet"
    ps.build(story, path, label)
