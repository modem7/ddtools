# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""The party workbook: a fillable PDF that any player fills in and hands to Claude.

Built from the character's campaign in ``character.yaml``: the party (still in it), the
campaign facts, and ``campaign.workbook`` (audience, campaign_line, battlefield,
not_allowed, example_place, combat_notes). The character's own row uses ``party_summary``.
Form fields have stable, versioned names (``v1.s<section>.<label>``, see
``ddtools.workbook_fields``) so a filled workbook can be read back by
``ddtools import-workbook``.

The workbook is a cover, the numbered sections in ``SECTIONS`` (each a heading plus a
builder function), and a closing "Hand It to Claude" section.

The ``attach`` variant (``ddtools.webapp``) is for a player who attaches their own
exported sheet instead of linking to D&D Beyond: it has no links, and its party table
is all that Claude is told about the teammates.

Run as a document script: ``script: ddtools:workbook`` in ``character.yaml``.
"""

from __future__ import annotations

import textwrap
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple
from xml.sax.saxutils import escape

from ddtools.config import (
    Character,
    PartyMember,
    is_present,
    load_character,
    output_path,
    updated_label,
)
from ddtools.pdfstyle import (
    ACCENT,
    EMBER,
    MUTED,
    NOTE_BG,
    WARN_BG,
    CondPageBreak,
    Field,
    Flowable,
    KeepTogether,
    P,
    PageBreak,
    ParagraphStyle,
    Spacer,
    Table,
    Ticks,
    bl,
    body,
    box,
    build,
    code,
    colors,
    h1,
    h2,
    mm,
    small,
    sub,
    table,
    title,
)
from ddtools.workbook_fields import field_key

FILE = "Party_Character_Guide_Workbook.pdf"

NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


step = ParagraphStyle("step", parent=body, fontName="DVB", textColor=ACCENT, spaceAfter=2)
EX_BG = colors.HexColor("#f5f0ea")
EX_EDGE = MUTED

# Section 1 labels that can be prefilled.
NAME_LABEL = "Character name"
PLAYER_LABEL = "Player name (and what to call you)"
CLASS_LABEL = "Race / class / subclass / level  (e.g. “Human Gunslinger, High Roller, level 3”)"


@dataclass
class _Workbook:
    """What the section builders need: the character, its campaign's workbook options and
    teammates, and the number of the section being built (it names the form fields)."""

    ch: Character
    options: dict[str, Any]  # campaign.workbook
    party: list[PartyMember]  # teammates still in the party
    section: int = 0
    attach: bool = False  # the player attaches their own exported sheet: no links
    prefill: Mapping[str, str] = field(default_factory=dict)  # section 1 label -> value

    @classmethod
    def of(
        cls, ch: Character, *, attach: bool = False, prefill: Mapping[str, str] | None = None
    ) -> _Workbook:
        party = [p for p in ch.campaign.get("party") or [] if is_present(ch, p["name"])]
        options = ch.campaign.get("workbook") or {}
        return cls(ch, options, party, attach=attach, prefill=prefill or {})

    def markup(self, text: str) -> str:
        """Text for a Paragraph. With ``attach`` it came from an uploaded sheet, so it is
        escaped; a campaign's own text may hold markup on purpose."""
        return escape(text) if self.attach else text

    @property
    def alone(self) -> bool:
        """An attach workbook made from one sheet: there is nobody else to ask about."""
        return self.attach and not self.party

    @property
    def first(self) -> str:
        """The character's first name."""
        return self.ch.name.split(" ")[0]

    def field(self, label: str, lines: int = 3) -> Field:
        value = self.prefill.get(label, "") if self.section == 1 else ""
        key = field_key(self.section, label)
        return Field(label, lines, key=key, value=value)

    def ticks(self, options: Sequence[str], cols: int = 3, **kw: float) -> Ticks:
        return Ticks(options, cols, key=field_key(self.section, options[0]), **kw)


class _Section(NamedTuple):
    """A numbered section: its heading, and the function that builds the rest."""

    num: int
    name: str  # Paragraph markup, e.g. "Build &amp; Levelling"
    mins: int
    build: Callable[[_Workbook], list[Flowable]]
    why: str
    skip: str | None = None
    why_attach: str | None = None  # replaces ``why`` in the attach variant
    why_alone: str | None = None  # replaces ``why`` when the attach variant has one sheet


def _callout(paras: list[Flowable], bg: colors.Color = NOTE_BG) -> Table:
    """A box with a gap above it. A ``Field`` ends exactly at its answer box, so a callout
    straight after one would paint over the box's border."""
    out = box(paras, bg=bg, edge=EX_EDGE if bg == EX_BG else EMBER)
    out.spaceBefore = 2 * mm
    return out


def example(t: str) -> Table:
    return _callout([P("<b>Example (Mossy):</b> " + t, small)], bg=EX_BG)


def _heading(s: _Section) -> list[Flowable]:
    out = [CondPageBreak(70 * mm), P(f"{s.num}. {s.name}", h1)]
    tag = f"<font color='#5b544c'><b>Time:</b> about {s.mins} min"
    if s.skip:
        tag += f"  ·  Skip if: {s.skip}"
    tag += "</font>"
    out += [P(tag, small), Spacer(1, 3), P("<b>Why:</b> " + s.why, body)]
    return out


def _cover(wb: _Workbook) -> list[Flowable]:
    """The cover: how it works, the ground rules, the short version, the tracker."""
    out: list[Flowable] = []
    out.append(P("Your Character Guide", title))
    out.append(
        P(
            f"A workbook for {wb.options.get('audience', 'your party')} · Fill it in, hand it to Claude, get back your own guide: "
            "levelling plan, combat cheat sheet, role-play help and DM notes.",
            sub,
        )
    )

    out.append(
        box(
            [
                P("<b>How this works, in 3 steps</b>", body),
                P(
                    "<b>1.</b> Fill in what you can. Type straight into the boxes, or print it and write.",
                    small,
                ),
                P(
                    "<b>2.</b> Give it to Claude (claude.ai) with your <b>exported character sheet</b> (PDF), and paste the prompt from the last page."
                    if wb.attach
                    else "<b>2.</b> Give it to Claude (claude.ai) with your <b>D&amp;D Beyond link</b>, and paste the prompt from the last page.",
                    small,
                ),
                P(
                    "<b>3.</b> Claude builds your guide. Ask it for changes until you like it. Come back and update it when you level up.",
                    small,
                ),
            ]
        )
    )
    out.append(Spacer(1, 6))
    out.append(
        box(
            [
                P("<b>The ground rules</b>", body),
                P(
                    "• <b>Nothing here is required.</b> Skip any box. Claude will work with whatever you give it and ask about the gaps.",
                    small,
                ),
                P(
                    "• <b>Bullet points and half-sentences are fine.</b> “grumpy, loves cheese, hates boats” is a perfectly good answer.",
                    small,
                ),
                P(
                    "• <b>No order needed.</b> Start wherever you like. Come back later. Do it over several sittings.",
                    small,
                ),
                P(
                    "• <b>Stuck on a box?</b> Leave it blank and write “help me with this” instead. That’s a great thing to give Claude.",
                    small,
                ),
            ],
            bg=WARN_BG,
        )
    )

    out.append(P("The Short Version", h2))
    out.append(
        P("Only got 10 minutes? Do these three and you’ll already get a useful guide:", body)
    )
    out.append(
        table(
            [
                ["", "Do this", "Section"],
                [
                    "☐",
                    "Export your character sheet as a PDF, ready to attach"
                    if wb.attach
                    else "Paste your D&amp;D Beyond link (and set the character to Public)",
                    "1",
                ],
                ["☐", "Paste your backstory, even a rough one", "3"],
                ["☐", "Tick what you want from your character, and what you find hard", "4"],
            ],
            [8, 132, 30],
        )
    )

    out.append(P("Progress Tracker", h2))
    out.append(
        P("Tick sections off as you go. Tick “skipped” too: skipping is a valid choice.", small)
    )
    out.append(Spacer(1, 3))
    out.append(
        table(
            [
                ["", "Section", "Time", "", "Section", "Time"],
                ["☐", "1. The basics", "3 min", "☐", "8. The people in your life", "5 min"],
                ["☐", "2. The one-line pitch", "3 min", "☐", "9. You and the party", "10 min"],
                [
                    "☐",
                    "3. Backstory",
                    "5 min",
                    "☐",
                    "10. Running gags &amp; side projects",
                    "5 min",
                ],
                ["☐", "4. What you want", "5 min", "☐", "11. In combat", "5 min"],
                [
                    "☐",
                    "5. Build &amp; levelling",
                    "5 min",
                    "☐",
                    "12. Hooks, secrets &amp; limits",
                    "5 min",
                ],
                [
                    "☐",
                    "6. Skills &amp; what you’re good at",
                    "3 min",
                    "☐",
                    "13. Questions for the DM",
                    "3 min",
                ],
                [
                    "☐",
                    "7. Personality &amp; voice",
                    "10 min",
                    "☐",
                    "14. Hand it to Claude",
                    "2 min",
                ],
            ],
            [7, 57, 21, 7, 57, 21],
        )
    )

    guide = "A guide with" if wb.attach else f"The same kind of guide {wb.first}’s player has:"
    others = "" if wb.alone else " your relationships with each teammate,"
    out.append(Spacer(1, 6))
    out.append(
        box(
            [
                P(
                    f"<b>What you get back.</b> {guide} a quick-start summary, a <b>combat cheat sheet</b> for "
                    "your current level, a levelling plan, <b>how to play your character</b> (especially in party scenes),"
                    f"{others} and a <b>DM notes</b> section with story hooks. You can also ask for a short <b>party handout</b> "
                    "(no spoilers) and a separate <b>DM brief</b>.",
                    small,
                )
            ]
        )
    )
    return out


def _basics(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(wb.field(NAME_LABEL, 1))
    out.append(wb.field(PLAYER_LABEL, 1))
    out.append(wb.field(CLASS_LABEL, 1))
    if wb.attach:
        out.append(Spacer(1, 4))
        out.append(
            box(
                [
                    P("<b>Attach your character sheet</b>", body),
                    P(
                        "On D&amp;D Beyond, open your character and choose <b>Export to PDF</b>. Attach that file when you give "
                        "Claude this workbook. Attach <b>your own</b> sheet only, never a teammate’s: theirs holds their secrets.",
                        small,
                    ),
                ],
                bg=WARN_BG,
            )
        )
        return out
    out.append(wb.field("D&D Beyond link  (e.g. https://www.dndbeyond.com/characters/12345678)", 1))
    out.append(Spacer(1, 4))
    out.append(
        box(
            [
                P("<b>Make your character readable first</b>", body),
                P(
                    "On D&amp;D Beyond: open your character → <b>Manage</b> (or the gear icon) → <b>Character Settings</b> → "
                    "<b>Character Privacy</b> → <b>Public</b>. Without this, Claude can’t open the link. "
                    "It only makes the sheet viewable, not editable.",
                    small,
                ),
            ],
            bg=WARN_BG,
        )
    )
    return out


def _pitch(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(P("Try one of these formulas:", body))
    out.extend(
        bl(
            [
                "<b>[Famous character] meets [another famous character].</b>",
                "<b>A [adjective] [role] who wants [goal] but [problem].</b>",
                "<b>[Character] if they were [job / situation].</b>",
            ]
        )
    )
    out.append(wb.field("Your pitch", 2))
    out.append(
        _callout(
            [
                P(
                    "<b>Meet Mossy Thistlewick</b>, our made-up example character for this workbook (she’s not in the party). "
                    "A gnome Circle of Spores Druid: a former royal food-taster, now a dungeon mushroom forager.",
                    small,
                )
            ]
        )
    )
    out.append(
        example(
            "“<i>Mary Poppins meets Gordon Ramsay</i>”: a cheerful, bossy nanny type who judges everyone’s cooking."
        )
    )
    return out


def _backstory(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.extend(
        bl(
            [
                "Paste your backstory as it is. Long, short, or bullet points.",
                "If you have two versions (a short one the party knows and a longer private one), paste both and say which is which.",
                "Unfinished? That’s fine. Write what you know and put “TBD” on the rest.",
            ]
        )
    )
    out.append(wb.field("Backstory (or where to find it, e.g. “it’s on my D&D Beyond sheet”)", 9))
    out.append(wb.field("What the rest of the party already knows about you", 2))
    out.append(wb.field("What the party doesn’t know yet (secrets). Goes in your DM notes only", 3))
    out.append(
        example(
            "The party knows she was sacked from the royal kitchens after a lord was poisoned at a banquet. "
            "They don’t know that she was the one who poisoned him, or why."
        )
    )
    return out


def _ticked(wb: _Workbook, label: str, options: Sequence[str], cols: int = 3) -> KeepTogether:
    """A label and its tick boxes, never split across a page."""
    return KeepTogether([P(label, step), wb.ticks(options, cols)])


def _wants(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        _ticked(
            wb,
            "In combat, I mostly want to… <font color='#5b544c'>(tick any)</font>",
            [
                "Deal big damage",
                "Hit lots of enemies at once",
                "Heal and protect",
                "Tank / hold the line",
                "Control the battlefield",
                "Buff my allies",
                "Be sneaky / scout",
                "Be the face in talks",
                "Solve puzzles / utility",
                "Be hard to kill",
                "Do cool stunts",
                "Not sure yet",
            ],
        )
    )
    out.append(
        _ticked(
            wb,
            "I find these hard… <font color='#5b544c'>(tick any. This is the most useful box in the workbook)</font>",
            [
                "Knowing what to say in party chat",
                "Talking to NPCs",
                "Deciding what to do on my turn",
                "Remembering my abilities",
                "Keeping track of resources",
                "Staying in character",
                "Knowing when to speak up",
                "Picking spells / feats",
                "Rules and edge cases",
                "Remembering the story so far",
                "Making decisions quickly",
                "Nothing in particular",
            ],
            cols=2,
        )
    )
    out.append(
        wb.field(
            "Anything else you want from this character (a story arc, a vibe, a moment you’re hoping for)",
            3,
        )
    )
    out.append(
        example(
            "Control first, support second. Wants a slow arc about forgiving herself. Finds talking to NPCs the hardest part, so the guide gives her "
            "“go-to moves” to use when she’s stuck."
        )
    )
    return out


def _build_and_levelling(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        wb.ticks(
            [
                "Suggest a plan for me",
                "I have a plan, check it",
                "I have a guide/video I’m following",
                "Keep it simple",
                "Optimise hard",
                "Flavour over power",
            ],
            cols=3,
        )
    )
    out.append(wb.field("Your plan, or a link / name of the build you’re following", 3))
    out.append(wb.field("Choices you’re unsure about (spells, feats, multiclassing, items)", 2))
    out.append(
        example(
            "Following a Spores Druid build from a YouTube guide. Unsure whether to take War Caster or Resilient (CON) first."
        )
    )
    return out


def _skills(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        wb.field(
            "Your top 3 skills or tools, and when they matter  (e.g. “Stealth: scouting ahead”)", 3
        )
    )
    out.append(wb.field("Things only you in the party can do", 2))
    out.append(wb.field("Things you’re bad at (useful for funny or dramatic moments)", 2))
    return out


def _personality(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        table(
            [
                ["", "Prompt", "Example (Mossy)"],
                [
                    "<b>Trait</b>",
                    "Something people notice within five minutes",
                    "Tastes everything first, including things she really shouldn’t",
                ],
                [
                    "<b>Ideal</b>",
                    "What they believe in",
                    "“Nobody fights well on an empty stomach.”",
                ],
                [
                    "<b>Bond</b>",
                    "Who or what they’d fight for",
                    "Old Mother Cap, the talking mushroom who taught her magic",
                ],
                [
                    "<b>Flaw</b>",
                    "What gets them in trouble",
                    "Can’t resist fixing other people’s food, or lives",
                ],
            ],
            [18, 72, 80],
        )
    )
    out.append(wb.field("Traits, ideals, bonds, flaws", 4))
    out.append(wb.field("How they talk (accent, speed, favourite words, nicknames for people)", 2))
    out.append(wb.field("2–3 catchphrases or things they’d say", 2))
    out.append(Spacer(1, 3))
    out.append(
        box(
            [
                P(
                    "<b>Idea to steal: “modes”.</b> Most characters switch between a few modes. Name 2–3 and write when each one shows up. "
                    "When you’re stuck in a scene, just pick the mode that fits.",
                    small,
                ),
                P(
                    "Mossy has <b>Nanny</b> (default: bossy and caring), <b>The Critic</b> (any time food is involved) and <b>Quiet Mossy</b> "
                    "(rare: something scares her, and the chatter stops).",
                    small,
                ),
            ]
        )
    )
    out.append(wb.field("Your character’s modes (optional)", 3))
    return out


def _people(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        wb.field(
            "Family, mentors, rivals, enemies, patrons, gods, exes, debts. Name + one line on each",
            5,
        )
    )
    out.append(
        example(
            "<b>Lord Hallowmere</b>, the noble who was poisoned (and survived). <b>Chef Barrow</b>, her old boss, who fired her. "
            "<b>Old Mother Cap</b>, the talking mushroom who taught her druid magic."
        )
    )
    return out


def _linked_party(wb: _Workbook) -> list[Flowable]:
    """The teammates with their D&D Beyond links."""
    out: list[Flowable] = []
    out.append(
        P(
            "Your teammates. Their D&amp;D Beyond links are included so Claude can read their sheets too.",
            body,
        )
    )
    out.append(
        table(
            [
                ["Character", "What we know", "D&amp;D Beyond"],
                [
                    f"<b>{wb.ch.name}</b>",
                    wb.ch.party_summary,
                    f"dndbeyond.com/characters/{wb.ch.dndbeyond_id}",
                ],
                *[
                    [
                        f"<b>{p['name']}</b>",
                        p.get("summary", ""),
                        f"dndbeyond.com/characters/{p['dndbeyond_id']}",
                    ]
                    for p in wb.party
                ],
            ],
            [34, 86, 50],
        )
    )
    return out


def _listed_party(wb: _Workbook) -> list[Flowable]:
    """The teammates as their sheets describe them, for the attach variant."""
    intro = (
        "Your teammates, from the sheets that were added. Claude reads this table, so you don’t need their sheets."
        if wb.party
        else "Only your own sheet was added, so the table lists just you. In the box below, write how you get on with others, if you like."
    )
    rows = [(wb.ch.name, wb.ch.party_summary)]
    rows += [(p["name"], p.get("summary", "")) for p in wb.party]
    return [
        P(intro, body),
        table(
            [
                ["Character", "What we know"],
                *[[f"<b>{wb.markup(name)}</b>", wb.markup(what)] for name, what in rows],
            ],
            [50, 120],
        ),
    ]


def _teammate_fields(wb: _Workbook) -> list[Field]:
    """A box for the character and for each teammate, labelled by first name."""
    names = [wb.ch.name] + [p["name"] for p in wb.party]
    firsts = [name.split(" ")[0] for name in names]
    if not wb.attach:
        return [wb.field(first, 2) for first in firsts]
    # Uploaded sheets can share a name, and a field name must be unique: use the full
    # name where first names clash, then a number.
    slugs = [field_key(wb.section, first) for first in firsts]
    used: set[str] = set()
    out = []
    for name, first, slug in zip(names, firsts, slugs, strict=True):
        label = name if slugs.count(slug) > 1 else first
        base = field_key(wb.section, label)
        key, text, n = base, label, 1
        while key in used:
            n += 1
            key, text = f"{base}-{n}", f"{label} ({n})"
        used.add(key)
        out.append(Field(text, 2, key=key))
    return out


def _party(wb: _Workbook) -> list[Flowable]:
    out = _listed_party(wb) if wb.attach else _linked_party(wb)
    out.append(Spacer(1, 4))
    if not wb.alone:
        out.append(P("For each teammate (skip yourself), answer any of these:", body))
        out.extend(
            bl(
                [
                    "What do you <b>think of them</b>? (Trust, annoyed by, impressed by, protective of, suspicious of…)",
                    "What would you <b>tease them about</b>? What would you <b>ask them</b>?",
                    "What could you <b>do together</b> in a fight? (Combos, protecting each other, covering weaknesses)",
                ]
            )
        )
    out.extend(_teammate_fields(wb))
    out.append(
        example(
            "Mossy treats her party’s barbarian like a child who needs feeding: she packs them labelled lunches, "
            "and takes it personally when they eat monster meat instead."
        )
    )
    return out


def _running_gags(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(wb.field("A habit, an object, a catchphrase or a bit you keep coming back to", 3))
    out.append(wb.field("Something they do in downtime (a job, a hobby, a scheme, a project)", 3))
    out.append(
        example(
            "<b>The star ratings</b>: she rates every meal the party eats out of five, out loud, including the ones cooked by enemies. "
            "<b>In downtime</b> she sells “dungeon-safe” mushroom jerky."
        )
    )
    return out


def _combat(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(wb.field("What do you usually do on your turn right now?", 2))
    out.append(
        wb.field(
            "What do you use your bonus action and reaction for? (or “I always forget I have them”)",
            2,
        )
    )
    out.append(wb.field("Situations where you’re not sure what to do", 2))
    for note in wb.options.get("combat_notes") or []:
        out.append(Spacer(1, 3))
        out.append(box([P(note, small)], bg=WARN_BG))
    return out


def _hooks(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        wb.field("Story moments you’d love to see (a reunion, a rival, a reveal, a big choice)", 3)
    )
    out.append(
        wb.field(
            "Where you’d like the character to end up (redemption, revenge, power, home, a surprise)",
            2,
        )
    )
    out.append(
        wb.field(
            "Things you’d rather avoid in your character’s story (topics, situations, anything)", 2
        )
    )
    out.append(
        example(
            f"Would love: Lord Hallowmere turning up in {wb.options.get('example_place', 'town')}, and a teammate finding out a big secret from her past."
        )
    )
    return out


def _dm_questions(wb: _Workbook) -> list[Flowable]:
    out: list[Flowable] = []
    out.append(
        wb.field(
            "Anything you’re unsure about (house rules, how a feature works here, anything unclear)",
            3,
        )
    )
    facts = wb.ch.campaign.get("facts") or []
    if not facts:
        return out
    out.append(Spacer(1, 3))
    out.append(P("Campaign Facts (so Claude gets them right)", h2))
    out.append(
        table(
            [["", ""], *[[f"<b>{f['label']}</b>", f["text"]] for f in facts]],
            [30, 140],
            header=False,
        )
    )
    return out


def _wrapped(text: str, first: str, rest: str) -> list[str]:
    """A prompt line wrapped to the code block, for text typed by whoever uses the page."""
    return textwrap.wrap(text, 73, initial_indent=first, subsequent_indent=rest)


def _prompt(wb: _Workbook) -> list[str]:
    """The main prompt to paste into Claude."""
    attached = "I've attached my filled-in character workbook"
    attached += " and my own exported character sheet." if wb.attach else "."
    if wb.alone:
        sheets = ["I only added my own sheet: ask me about the rest of my party."]
    elif wb.attach:
        sheets = [
            "My party is in the table in section 9 of the workbook. You have my own",
            "character sheet only, not my teammates'.",
        ]
    else:
        sheets = [
            "My character: https://www.dndbeyond.com/characters/[your ID]",
            "(If you can't open that page, try:",
            " https://character-service.dndbeyond.com/character/v5/character/[your ID] )",
            "",
            "My party (read their sheets too):",
            f" {wb.ch.name:<20}https://www.dndbeyond.com/characters/{wb.ch.dndbeyond_id}",
            *[
                f" {p['name']:<20}https://www.dndbeyond.com/characters/{p['dndbeyond_id']}"
                for p in wb.party
            ],
        ]
    fighting = ["    reaction)"]
    if battlefield := wb.options.get("battlefield"):
        text = f"reaction), including where I'm fighting on {battlefield}"
        fighting = _wrapped(text, "    ", "    ") if wb.attach else [f"    {text}"]
    if wb.alone:
        together = [
            " 5. How I get on with others, with ideas for scenes",
            " 6. Tactics: how to get the most from my abilities in a group",
        ]
    else:
        together = [
            " 5. My relationship with each teammate, with ideas for scenes",
            " 6. Party tactics: combos and how we cover each other",
        ]
    allowed = " - Only use content the campaign allows"
    allowed += f" ({wb.options['not_allowed']})." if wb.options.get("not_allowed") else "."
    return [
        *textwrap.wrap(
            f"I play [character name] in {wb.options.get('campaign_line', 'a D&D 5e campaign')}. "
            + attached,
            73,
        ),
        "",
        *sheets,
        "",
        "Please make me a character guide as a PDF, with:",
        " 1. A one-page summary of who my character is and where I am now",
        " 2. A combat cheat sheet for my current level (action, bonus action,",
        *fighting,
        " 3. A levelling plan for the next few levels, with reasons",
        " 4. How to play my character: personality, voice, example lines,",
        "    and go-to moves for when I'm stuck in a scene",
        *together,
        " 7. DM notes: key NPCs, story hooks, my secrets, open questions",
        "",
        "How to build it:",
        " - Read my sheet, and the campaign guide if I've attached it. Where",
        "   they disagree, follow my sheet and list it as a question for the DM.",
        *(_wrapped(allowed.strip(), " ", "   ") if wb.attach else [allowed]),
        " - Give your own recommendations with reasons, even if they differ",
        "   from any build guide I mention.",
        " - If a rule is unclear, write your assumption and mark it 'check with",
        "   DM'. Don't invent things the DM decides: leave [placeholders].",
        " - Look up setting lore only where it helps role-play or DM hooks.",
        "",
        "Layout:",
        " - A4, clear headings, and the same structure in every section.",
        " - A TL;DR at the top. Short sentences, one idea per bullet, tables",
        "   instead of long paragraphs, bold key words, plain language.",
        "   Explain any jargon the first time it appears.",
        " - Put the combat cheat sheet on its own page(s) so I can print it.",
        " - British English.",
        " - Before giving me the PDF, render each page and check for cut-off",
        "   text, headings stranded at the bottom of a page, and big gaps.",
        "",
        "Ask me about anything missing before you guess.",
    ]


def _hand_it_to_claude(wb: _Workbook) -> list[Flowable]:
    """The last section: what Claude needs, the prompts to paste, and follow-ups."""
    n = 1 + len(wb.party)
    links = NUMBERS[n] if n < len(NUMBERS) else str(n)
    out: list[Flowable] = []
    out.append(PageBreak())
    out.append(P("14. Hand It to Claude", h1))
    out.append(P("First: What Claude Needs (one time, 2 minutes)", h2))
    out.append(
        P("These are the only things used to make the guides. No plugins or extra add-ons.", body)
    )
    out.append(
        table(
            [
                ["Claude needs to…", "What to do"],
                [
                    "<b>Read your character</b>",
                    "Export your character sheet as a PDF (section 1) and attach <b>your own</b> one, never a teammate’s: theirs holds their secrets"
                    if wb.attach
                    else "Set your D&amp;D Beyond character to <b>Public</b> (section 1) and include the link",
                ],
                [
                    "<b>Look up lore</b>" if wb.attach else "<b>Open links and look up lore</b>",
                    "<b>Claude chat:</b> Settings → Capabilities → turn on <b>web search</b>. <b>Claude Code:</b> nothing to do",
                ],
                [
                    "<b>Make and check the PDF</b>",
                    "<b>Claude chat:</b> Settings → Capabilities → turn on <b>code execution and file creation</b>. <b>Claude Code:</b> nothing to do",
                ],
                [
                    "<b>Know the house rules</b>",
                    "Attach the <b>campaign’s character creation guide</b> (PDF) if you have it. Ask the DM for a copy if not",
                ],
            ],
            [44, 126],
        )
    )
    paste: list[Flowable] = [P("Then: Paste the Prompt", h2)]
    paste.append(
        P(
            "Start a new chat in Claude (or a new Claude Code session), attach this filled-in PDF (or paste your answers)"
            + (" and your own exported sheet, then" if wb.attach else ", and")
            + " copy in the prompt below. Change anything in [brackets].",
            body,
        )
    )
    paste.append(Spacer(1, 3))
    paste.append(code(_prompt(wb)))
    # An uploader's long options can push the block over the page: take its heading with it.
    out.extend([KeepTogether(paste)] if wb.attach else paste)
    out.append(Spacer(1, 6))
    out.append(
        KeepTogether(
            [
                P("One More: All Three PDFs at Once", h2),
                P(
                    (
                        "Want the full set?"
                        if wb.attach
                        else f"Want the full set, like {wb.first}’s player has?"
                    )
                    + " Use this after the main prompt (or instead of it):",
                    body,
                ),
                Spacer(1, 3),
                code(
                    [
                        "Using my workbook and my own exported sheet, create THREE separate PDFs,"
                        if wb.attach
                        else "Using my workbook and the D&D Beyond links, create THREE separate PDFs,",
                        "all in the same style:",
                        "",
                        " 1. PERSONAL GUIDE: everything, for me. Summary, combat cheat sheet,",
                        "    levelling plan, how to play my character, relationships, tactics,"
                        if wb.alone
                        else "    levelling plan, how to play my character, teammates, tactics,",
                        "    DM notes and open questions.",
                        "",
                        " 2. PARTY HANDOUT (2-3 pages): safe to share with the group. Who my",
                        "    character is (only what the party already knows), what they can",
                        "    do for the party, and easy ways to play off them. Leave out my",
                        "    secrets, DM notes and anything that would spoil a future story",
                        "    moment between characters.",
                        "",
                        " 3. DM BRIEF: for my DM. What the party knows vs what they don't,",
                        "    my secrets, key NPCs, my arc, story hooks, what I want from the",
                        "    character, things I'd rather avoid, and my open rules questions.",
                        "",
                        "In the party handout, no hints either: examples, catchphrases and",
                        "jokes mustn't point at a secret. Follow the same build and layout",
                        "rules as above.",
                        "",
                        "Before you start, tell me which of my details you're treating as",
                        "secret, so I can check nothing spoilery ends up in the party handout.",
                    ]
                ),
            ]
        )
    )
    out.append(CondPageBreak(80 * mm))
    out.append(P("Useful Follow-Ups", h2))
    out.append(P("Once you have your guide, you can ask Claude for more. Copy any of these:", body))
    out.append(
        table(
            [
                ["Ask for", "Prompt"],
                *(
                    []
                    if wb.alone
                    else [
                        [
                            "<b>A party overview</b>",
                            "“Using the party table in my workbook, give me a party overview: who does what, gaps we have, and combos between us.”"
                            if wb.attach
                            else f"“Read all {links} D&amp;D Beyond links and give me a party overview: who does what, gaps we have, and combos between us.”",
                        ]
                    ]
                ),
                [
                    "<b>A party handout</b>",
                    "“Make a 2-page handout I can share with my party. Nothing from my secrets or DM notes.”",
                ],
                [
                    "<b>A DM brief</b>",
                    "“Make a separate brief for my DM with my hooks, secrets, arc and open rules questions.”",
                ],
                [
                    "<b>Help in the moment</b>",
                    "“My character just [situation]. Give me three things they might say.”",
                ],
                [
                    "<b>Level-up</b>",
                    "“I just hit level [X]. Update my cheat sheet and levelling plan.”",
                ],
                [
                    "<b>After a session</b>",
                    "“Here’s what happened last session: […]. Update my guide and suggest new hooks.”",
                ],
                [
                    "<b>A scene</b>" if wb.alone else "<b>A teammate scene</b>",
                    "“Give me an in-character conversation starter between my character and "
                    + ("[name].”" if wb.alone else "[teammate].”"),
                ],
            ],
            [36, 134],
        )
    )
    out.append(Spacer(1, 6))
    out.append(
        box(
            [
                P(
                    "<b>Keep this workbook.</b> When your character changes (new level, big story moment, new backstory reveal), "
                    "update the relevant box and ask Claude to update your guide. Small, frequent updates are easier than one big one.",
                    small,
                )
            ]
        )
    )
    return out


# The numbered sections, in order. "Hand It to Claude" (14) follows them and has no fields.
SECTIONS = [
    _Section(
        1,
        "The Basics",
        3,
        _basics,
        why="the character sheet does most of the work. Claude can read your D&amp;D Beyond character directly, "
        "so it knows your stats, spells, items and features without you typing them out.",
        why_attach="the character sheet does most of the work. Claude can read the sheet you attach, "
        "so it knows your stats, spells, items and features without you typing them out.",
    ),
    _Section(
        2,
        "The One-Line Pitch",
        3,
        _pitch,
        why="one sentence gives Claude (and you) a compass. Every time you’re unsure what your character would do, "
        "you can check it against this.",
        skip="you really can’t think of one. Claude can suggest a few from your backstory.",
    ),
    _Section(
        3,
        "Backstory",
        5,
        _backstory,
        why="this is where DM hooks and role-play ideas come from. Even a messy paragraph gives Claude a lot to work with.",
    ),
    _Section(
        4,
        "What You Want From Your Character",
        5,
        _wants,
        why="a guide should be built around what <i>you</i> find fun and what you find hard, "
        "not just what’s mathematically strongest.",
    ),
    _Section(
        5,
        "Build &amp; Levelling",
        5,
        _build_and_levelling,
        why="Claude can plan your next levels, check your choices against the house rules, and turn it all "
        "into a one-page cheat sheet.",
        skip="you’d rather Claude suggest a plan from scratch. Just tick the first box.",
    ),
    _Section(
        6,
        "Skills &amp; What You’re Good At",
        3,
        _skills,
        why="most of the game isn’t combat. Knowing your best skills tells you when to step forward.",
    ),
    _Section(
        7,
        "Personality &amp; Voice",
        10,
        _personality,
        why="this becomes the “how to play them” part of your guide: ready-made lines and reactions "
        "you can reach for mid-session.",
        skip="you’d rather describe the vibe and let Claude write the rest.",
    ),
    _Section(
        8,
        "The People in Your Life",
        5,
        _people,
        why="NPCs are the DM’s easiest hooks. Every name you give is a story waiting to happen.",
        skip="your backstory already covers it.",
    ),
    _Section(
        9,
        "You and the Party",
        10,
        _party,
        why="party scenes are where most people get stuck. A clear idea of how you feel about each "
        "teammate gives you something to say.",
        why_alone="party scenes are where most people get stuck. A clear idea of how you act around "
        "others gives you something to say.",
    ),
    _Section(
        10,
        "Running Gags &amp; Side Projects",
        5,
        _running_gags,
        why="a recurring bit gives you something to do in every scene without having to "
        "think of something new.",
        skip="nothing comes to mind. These often appear on their own after a few sessions.",
    ),
    _Section(
        11,
        "In Combat",
        5,
        _combat,
        why="your cheat sheet will list your best move for each situation, so you’re not scrolling through "
        "your sheet when it’s your turn.",
    ),
    _Section(
        12,
        "Hooks, Secrets &amp; Limits",
        5,
        _hooks,
        why="this becomes the DM notes section. It helps the DM give your character "
        "story moments you’ll actually enjoy.",
    ),
    _Section(
        13,
        "Questions for the DM",
        3,
        _dm_questions,
        why="writing down rules questions stops them getting lost, and the guide can track the answers.",
        skip="you have none. You can always add them later.",
    ),
]


def story(
    ch: Character, *, attach: bool = False, prefill: Mapping[str, str] | None = None
) -> list[Flowable]:
    """The workbook's flowables, for a character.

    ``attach`` makes the variant for a player who attaches their exported sheet; then all
    the character's and party's text is escaped. ``prefill`` maps a section 1 field label
    (``NAME_LABEL``, ``PLAYER_LABEL``, ``CLASS_LABEL``) to the text already in its box.
    """
    wb = _Workbook.of(ch, attach=attach, prefill=prefill)
    out = _cover(wb)
    for s in SECTIONS:
        wb.section = s.num
        if wb.attach and s.why_attach:
            s = s._replace(why=s.why_attach)
        if wb.alone and s.why_alone:
            s = s._replace(why=s.why_alone)
        out += _heading(s)
        out += s.build(wb)
    out += _hand_it_to_claude(wb)
    return out


def write_workbook(
    ch: Character, out: Path, *, attach: bool = False, prefill: Mapping[str, str] | None = None
) -> Path:
    """Write the workbook PDF for ``ch`` to ``out``. See ``story`` for the options."""
    label = f"Your Character Guide — Workbook · {updated_label(ch)}"
    build(story(ch, attach=attach, prefill=prefill), out, label)
    return out


def build_workbook(
    ch: Character | None = None,
    *,
    attach: bool = False,
    prefill: Mapping[str, str] | None = None,
) -> Path:
    """Write the workbook PDF for ``ch`` (default: the character being built)."""
    ch = ch or load_character()
    return write_workbook(ch, output_path(ch, FILE), attach=attach, prefill=prefill)


if __name__ == "__main__":
    build_workbook()
