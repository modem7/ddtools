# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""The web page's documents: made-up export sheets in, a workbook or cheat sheet out."""

import zipfile
from datetime import date

import pypdf
import pytest

from ddtools import webapp
from ddtools.sheetpdf import read_sheet
from sheet_fixture import PRIVATE, STATS, make_sheet

TODAY = date(2026, 9, 28)
NAME = "Character name"
PLAYER = "Player name (and what to call you)"


@pytest.fixture
def sheets(tmp_path):
    """Read made-up sheets; each argument is one sheet's fields."""

    def read(*people):
        out = []
        for i, fields in enumerate(people):
            path = make_sheet(tmp_path / f"sheet{i}.pdf", **fields)
            out.append(read_sheet(path, path.name))
        return out

    return read


def _build(tmp_path, party, index=0, **options):
    return webapp.workbook_pdf(party, index, options, TODAY, tmp_path / "out")


def _text(pdf):
    return " ".join(" ".join(p.extract_text() for p in pypdf.PdfReader(pdf).pages).split())


def _fields(pdf):
    return pypdf.PdfReader(pdf).get_fields()


def _widgets(pdf):
    return [a.get_object() for p in pypdf.PdfReader(pdf).pages for a in p.get("/Annots", [])]


def _by_label(pdf):
    return {str(f.get("/TU")): str(f.get("/V", "")) for f in _fields(pdf).values()}


def _party_fields(pdf):
    return [
        (name, str(f.get("/TU"))) for name, f in _fields(pdf).items() if name.startswith("v1.s9.")
    ]


BRAM = {"CharacterName": "Bramble Reed", "RACE": "Elf", "CLASS  LEVEL": "Rogue 3"}


def test_web_workbook_is_prefilled(tmp_path, sheets):
    out = _build(tmp_path, sheets({}, BRAM))
    values = _by_label(out)
    assert out.name == "Ash_Vale_Workbook.pdf"
    assert values[NAME] == "Ash Vale"
    assert values[PLAYER] == "Sam"
    assert next(v for k, v in values.items() if k.startswith("Race / class")) == "Human, Fighter 3"
    text = _text(out)
    assert "Bramble Reed Elf, Rogue 3" in text
    assert "updated 28 Sep 2026" in text


def test_blank_player_and_species_leave_the_boxes_empty(tmp_path, sheets):
    out = _build(tmp_path, sheets({"PLAYER NAME": "", "RACE": ""}))
    values = _by_label(out)
    assert values[PLAYER] == ""
    assert next(v for k, v in values.items() if k.startswith("Race / class")) == "Fighter 3"


def test_web_workbook_has_no_links(tmp_path, sheets):
    out = _build(tmp_path, sheets({}, BRAM))
    text = _text(out)
    assert "dndbeyond.com" not in text
    assert "Public" not in text
    assert "D&D Beyond link" not in text
    assert "player has" not in text
    assert "never a teammate’s" in text
    assert "party table" in text
    assert "Campaign Facts" not in text
    assert not any(name.startswith("v1.s1.d-d-beyond-link") for name in _fields(out))


def test_options_reach_the_prompt_and_long_ones_are_wrapped(tmp_path, sheets):
    out = _build(
        tmp_path,
        sheets({}),
        campaign_line="The Salt Road",
        not_allowed="no marsh " * 20,
        battlefield="the marsh " * 20,
    )
    lines = [line for p in pypdf.PdfReader(out).pages for line in p.extract_text().splitlines()]
    assert "I play [character name] in The Salt Road." in _text(out)
    assert _text(out).count("marsh") == 40
    assert all(len(line) <= 80 for line in lines if "marsh" in line)


def test_blank_options_are_absent(tmp_path, sheets):
    out = _build(tmp_path, sheets({}), campaign_line=" ", not_allowed="", battlefield="  ")
    text = _text(out)
    assert "in a D&D 5e campaign." in text
    assert "where I'm fighting" not in text
    assert "campaign allows." in text


def test_private_fields_never_reach_any_document(tmp_path, sheets):
    secret = [{name: f"SECRET{n}{i}" for i, name in enumerate(PRIVATE)} for n in ("a", "b")]
    party = sheets(secret[0], {**BRAM, **secret[1]})
    assert all("SECRET" not in repr(s) for s in party)
    for index in range(len(party)):
        out = _build(tmp_path, party, index)
        reader = pypdf.PdfReader(out)
        everything = _text(out) + repr(dict(reader.metadata or {}))
        everything += "".join(
            f"{name}{f.get('/V')}{f.get('/DV')}{f.get('/TU')}"
            for name, f in reader.get_fields().items()
        )
        assert "SECRET" not in everything
        assert b"SECRET" not in out.read_bytes()
        summary = webapp.summary((tmp_path / f"sheet{index}.pdf").read_bytes(), "x.pdf")
        assert "SECRET" not in repr(summary)


def test_markup_characters_in_a_name_survive(tmp_path, sheets):
    odd = {"CharacterName": "Zoë <b>& Co", "RACE": "Half<Elf> & Co", "PLAYER NAME": "A&B (Ren)"}
    party = sheets(odd, BRAM)
    for index in (0, 1):
        assert "Zoë <b>& Co Half<Elf> & Co, Fighter 3" in _text(_build(tmp_path, party, index))
    values = _by_label(_build(tmp_path, party, 0))
    assert values[NAME] == "Zoë <b>& Co"
    assert values[PLAYER] == "A&B (Ren)"


def test_names_outside_latin_1_build(tmp_path, sheets):
    long = "Łukasz " + "Wielokrotny " * 12
    party = sheets({"CharacterName": long, "PLAYER NAME": "Żaneta"})
    out = _build(tmp_path, party)
    values = _by_label(out)
    assert values[NAME] == long.strip()
    assert values[PLAYER] == "Żaneta"
    name_box = next(w for w in _widgets(out) if str(w.get("/TU")) == NAME)
    assert name_box.get("/MaxLen", len(long)) >= len(long.strip())


def test_a_curly_apostrophe_is_kept_in_the_box(tmp_path, sheets):
    out = _build(tmp_path, sheets({"CharacterName": "Kel’Ara", "PLAYER NAME": "D’Arcy"}))
    values = _by_label(out)
    assert values[NAME] == "Kel’Ara"
    assert values[PLAYER] == "D’Arcy"
    assert "Kel’Ara Human, Fighter 3" in _text(out)


def test_same_first_names_give_unique_fields(tmp_path, sheets):
    party = sheets({}, {"CharacterName": "Ash Brook"}, {"CharacterName": "Ash Brook"}, BRAM)
    fields = _party_fields(_build(tmp_path, party))
    assert [label for _, label in fields] == ["Ash Vale", "Ash Brook", "Ash Brook (2)", "Bramble"]
    assert len({name for name, _ in fields}) == 4
    out = _build(tmp_path, party)
    assert len(_fields(out)) == len(_widgets(out)), "no two boxes share a field name"


@pytest.mark.parametrize("name", ["Aaaaaaaaaa " * 8, "竜", "Zoë"])
def test_names_with_the_same_slug_give_unique_fields(tmp_path, sheets, name):
    other = "Zoé" if name == "Zoë" else name
    party = sheets({"CharacterName": name}, {"CharacterName": other}, {"CharacterName": other})
    fields = _party_fields(_build(tmp_path, party))
    assert len(fields) == 3
    assert len({n for n, _ in fields}) == 3


def test_one_sheet_has_no_teammates(tmp_path, sheets):
    out = _build(tmp_path, sheets({}))
    text = _text(out)
    assert [label for _, label in _party_fields(out)] == ["Ash"]
    assert "Only your own sheet was added" in text
    assert "all one" not in text and "Your teammates" not in text
    section = text[text.index("9. You and the Party") : text.index("10. Running Gags")]
    assert "skip yourself" not in section
    assert "teammate" not in section.lower()
    assert "write how you get on with others" in section


def test_teammates_keep_the_section_9_questions(tmp_path, sheets):
    assert "For each teammate (skip yourself)" in _text(_build(tmp_path, sheets({}, BRAM)))


@pytest.mark.parametrize("people", [({},), ({}, BRAM, BRAM)])
def test_no_text_box_has_a_length_limit(tmp_path, sheets, people):
    boxes = [w for w in _widgets(_build(tmp_path, sheets(*people))) if w.get("/FT") == "/Tx"]
    assert len(boxes) > 20
    assert [str(w.get("/TU")) for w in boxes if "/MaxLen" in w] == []


def test_file_names_are_unique_per_index(tmp_path, sheets):
    party = sheets(
        {},
        {},
        {"CharacterName": "Ash Vale 2"},
        {"CharacterName": "../<>"},
    )
    names = [_build(tmp_path, party, i).name for i in range(len(party))]
    assert names == [
        "Ash_Vale_Workbook.pdf",
        "Ash_Vale_2_Workbook.pdf",
        "Ash_Vale_2_2_Workbook.pdf",
        "Character_Workbook.pdf",
    ]


def test_summary_returns_header_fields(tmp_path):
    data = make_sheet(tmp_path / "a.pdf").read_bytes()
    assert webapp.summary(data, "a.pdf") == {
        "name": "Ash Vale",
        "species": "Human",
        "classes": "Fighter 3",
        "level": 3,
    }


LONG = {
    "CharacterName": "Aldo " * 300,
    "RACE": "Elf" * 2000,
    "CLASS  LEVEL": "Fighter 1 / " * 300,
    "PLAYER NAME": "Sam " * 400,
}
LONG_OPTIONS = {
    "campaign_line": "salt " * 500,
    "not_allowed": "marsh " * 420,
    "battlefield": "reed" * 700,
}


@pytest.mark.parametrize("index", [0, 1])
def test_very_long_values_build_and_are_shortened(tmp_path, sheets, index):
    party = sheets(LONG, BRAM)
    out = _build(tmp_path, party, index, **LONG_OPTIONS)
    text = _text(out)
    assert "…" in text
    assert text.count("marsh") <= 100
    labels = [label for _, label in _party_fields(out)]
    assert all(len(label) <= 64 for label in labels)
    if index == 0:
        assert _by_label(out)[NAME] == ("Aldo " * 300).strip(), "the box keeps the whole name"


def test_very_long_values_on_one_sheet_build(tmp_path, sheets):
    assert _build(tmp_path, sheets(LONG), **LONG_OPTIONS).is_file()


# What may still say "teammate" with one sheet: a warning, and a worked example.
EXPECTED_TEAMMATE = ("never a teammate’s", "a teammate finding out a big secret")


def test_one_sheet_document_assumes_no_teammates(tmp_path, sheets):
    text = _text(_build(tmp_path, sheets({})))
    for phrase in EXPECTED_TEAMMATE:
        text = text.replace(phrase, "")
    for absent in (
        "teammate",
        "table in section 9",
        "party overview",
        "between us",
        "we cover each other",
    ):
        assert absent not in text.lower(), absent
    assert "I only added my own sheet" in text
    assert "How I get on with others" in text


def test_several_sheets_keep_the_teammate_prompts(tmp_path, sheets):
    text = _text(_build(tmp_path, sheets({}, BRAM)))
    for phrase in (
        "your relationships with each teammate",
        "My party is in the table in section 9",
        "My relationship with each teammate",
        "A party overview",
        "A teammate scene",
    ):
        assert phrase in text, phrase


def test_the_prompt_stays_with_its_heading_when_options_are_long(tmp_path, sheets):
    out = _build(tmp_path, sheets({}), **LONG_OPTIONS)
    pages = [" ".join(p.extract_text().split()) for p in pypdf.PdfReader(out).pages]
    page = next(p for p in pages if "Then: Paste the Prompt" in p)
    assert "Ask me about anything missing" in page


def _cheat(tmp_path, party, index=0):
    return webapp.cheat_sheet_pdf(party, index, tmp_path / "out")


def test_cheat_sheet_has_the_numbers_and_the_names(tmp_path, sheets):
    out = _cheat(tmp_path, sheets(STATS))
    assert out.name == "Ash_Vale_Cheat_Sheet.pdf"
    text = _text(out)
    for said in (
        "Ash Vale",
        "Human, Fighter 3",
        "Sailor",
        "AC 18",
        "HP 28",
        "Speed 30 ft. (Walking)",
        "Initiative +2",
        "Proficiency +2",
        "Hit dice 3d10",
        "Spell save DC 12",
        "Spell attack +4",
        "Passive Perception 13",
        "Passive Insight 11",
        "Passive Investigation 10",
        "1st level 2 Slots OO",
        "Strength Dexterity Constitution Intelligence Wisdom Charisma",
        "Score 16 14 8",
        "Modifier +3 +2 -1",
        "Save +5 •",
        "• Athletics +5",
        "• proficient",
        "Stealth +2",
        "Resistances - Cold",
        "Advantage against being charmed",
        "Longsword +5 1d8+3 Slashing",
        "Sling +4 1d4+2 Bludgeoning",
        "Rope × 2 · Lucky Charm (attuned)",
        "42 GP",
        "7 SP",
    ):
        assert said in text, said


def test_cheat_sheet_sorts_what_you_can_do_on_your_turn(tmp_path, sheets):
    text = _text(_cheat(tmp_path, sheets(STATS)))
    turn = text[text.index("On your turn") : text.index("Spells by level")]
    assert "Actions: Spark, Second Wind" in turn
    assert "Bonus actions: Quick Mend, Nimble Step" in turn
    assert "Reactions: Ward, Parry Stance" in turn
    assert "Special: Old Grudge" in turn
    assert "Standard Actions" not in text


def test_cheat_sheet_lists_spells_by_level(tmp_path, sheets):
    text = _text(_cheat(tmp_path, sheets(STATS)))
    spells = text[text.index("Spells by level") : text.index("Features")]
    assert spells.index("Cantrips") < spells.index("Spark") < spells.index("1st level")
    assert spells.index("1st level") < spells.index("Ward") < spells.index("Quick Mend")
    assert "yes Spark Action 60 ft. +4 Instantaneous Wizard" in spells
    assert "always Ward Reaction Self -- 1 minute yes Wizard" in spells


def _editions(**changes):
    """A second row for the made-up "Ward", as an export lists both editions of a spell."""
    ward = {key[:-1]: value for key, value in STATS.items() if key.endswith("1") and "spell" in key}
    del ward["spellHeader"], ward["spellSlotHeader"]
    second = {**ward, **changes}
    return {**STATS, "spellPage1": "PHB 287", **{f"{k}9": v for k, v in second.items()}}


def _parts(text):
    """The "On your turn" lists and the spell table."""
    turn, spells = text.index("On your turn"), text.index("Spells by level")
    return text[turn:spells], text[spells : text.index("Features")]


def test_cheat_sheet_tells_two_editions_of_a_spell_apart_by_page(tmp_path, sheets):
    turn, spells = _parts(_text(_cheat(tmp_path, sheets(_editions(spellPage="PHB-2024 339")))))
    assert "Wizard PHB 287" in spells
    assert "Wizard PHB-2024 339" in spells
    assert turn.count("Ward") == 1
    assert "(PHB" not in turn


def test_cheat_sheet_names_the_edition_where_casting_times_differ(tmp_path, sheets):
    two = _editions(spellPage="PHB-2024 339", spellCastingTime="1BA")
    turn, _ = _parts(_text(_cheat(tmp_path, sheets(two))))
    assert "Bonus actions: Quick Mend, Ward (PHB-2024), Nimble Step" in turn
    assert "Reactions: Ward (PHB), Parry Stance" in turn


def test_cheat_sheet_lists_identical_spell_rows_once(tmp_path, sheets):
    _, spells = _parts(_text(_cheat(tmp_path, sheets(_editions(spellPage="PHB 287")))))
    assert spells.count("Ward") == 1


def test_cheat_sheet_drops_the_null_from_a_range(tmp_path, sheets):
    odd = {**STATS, "spellRange0": "120 ft./30 ft. null", "spellRange1": "null"}
    text = _text(_cheat(tmp_path, sheets(odd)))
    assert "120 ft./30 ft. +4" in text
    assert "null" not in text


def test_cheat_sheet_gives_feature_names_and_pages_only(tmp_path, sheets):
    text = _text(_cheat(tmp_path, sheets(STATS)))
    features = text[text.index("Features") : text.index("Items")]
    assert "Fighter features: Fighting Style (PHB 72), Archery (PHB 72), The Iron Path" in features
    assert "Feats: Table Joke" in features
    assert "Short Rest" not in features
    assert "PROSE" not in text


def test_cheat_sheet_never_copies_private_fields(tmp_path, sheets):
    party = sheets({**STATS, **{name: f"SECRET{i}" for i, name in enumerate(PRIVATE)}})
    out = _cheat(tmp_path, party)
    assert "SECRET" not in _text(out) + repr(dict(pypdf.PdfReader(out).metadata or {}))
    assert b"SECRET" not in out.read_bytes()


def test_cheat_sheet_holds_one_character_only(tmp_path, sheets):
    text = _text(_cheat(tmp_path, sheets({}, {**STATS, **BRAM})))
    for absent in ("Bramble", "Longsword", "Spark"):
        assert absent not in text


def test_a_bare_sheet_leaves_empty_sections_out(tmp_path, sheets):
    text = _text(_cheat(tmp_path, sheets({})))
    assert "Ash Vale" in text
    for absent in ("On your turn", "Spells", "Features", "Items", "Abilities", "Defences"):
        assert absent not in text, absent


def test_cheat_sheet_shows_sheet_text_as_typed(tmp_path, sheets):
    odd = {"CharacterName": "Zoë <b>& Co", "Wpn Name": "<font size=99>Axe & Co"}
    text = _text(_cheat(tmp_path, sheets(odd)))
    assert "Zoë <b>& Co" in text
    assert "<font size=99>Axe & Co" in text


def test_a_long_character_builds_on_more_pages(tmp_path, sheets):
    many = {f"Eq Name{n}": f"Trinket {n}" for n in range(600)}
    long = {"Wpn Name": "Blade " * 500, "Defenses": "Cold " * 900, "AC": "9" * 900}
    out = _cheat(tmp_path, sheets({**many, **long}))
    text = _text(out)
    assert len(pypdf.PdfReader(out).pages) > 1
    assert "Trinket 599" in text
    assert "…" in text


def test_everything_downloads_as_one_zip(tmp_path, sheets):
    party = sheets(STATS, {**BRAM}, {})
    out = webapp.party_zip(party, {"campaign_line": "The Salt Road"}, TODAY, tmp_path / "out")
    assert out.name == "ddsheets.zip"
    with zipfile.ZipFile(out) as archive:
        assert sorted(archive.namelist()) == [
            "Ash_Vale_2_Cheat_Sheet.pdf",
            "Ash_Vale_2_Workbook.pdf",
            "Ash_Vale_Cheat_Sheet.pdf",
            "Ash_Vale_Workbook.pdf",
            "Bramble_Reed_Cheat_Sheet.pdf",
            "Bramble_Reed_Workbook.pdf",
        ]
        assert all(archive.read(name)[:5] == b"%PDF-" for name in archive.namelist())


def test_short_words_tell_a_title_from_a_sentence(tmp_path, sheets):
    fields = {
        "Actions1": "=== ACTIONS ===\nSpeak with Animals\n     x\n\nYou can do it as I do\n",
        "FeaturesTraits1": "* One with Shadows • PHB 110\n\n| Roll | Effect",
    }
    text = _text(_cheat(tmp_path, sheets(fields)))
    assert "Speak with Animals" in text
    assert "One with Shadows (PHB 110)" in text
    assert "as I do" not in text
    assert "Effect" not in text


def test_an_entry_that_starts_the_second_box_is_kept(tmp_path, sheets):
    fields = {
        "Actions1": "=== ACTIONS ===\nFirst Move\n     x",
        "Actions2": "Shove Them\n     Text",
    }
    assert "First Move, Shove Them" in _text(_cheat(tmp_path, sheets(fields)))


def test_later_action_and_feature_boxes_are_read(tmp_path, sheets):
    fields = {
        "Actions3": "=== ACTIONS ===\nThird Box Move",
        "FeaturesTraits4": "* Fourth Box Gift • PHB 1",
    }
    text = _text(_cheat(tmp_path, sheets(fields)))
    assert "Third Box Move" in text
    assert "Fourth Box Gift" in text


def test_slots_stay_with_their_own_level(tmp_path, sheets):
    fields = {
        "spellHeader2": "=== 1st LEVEL ===",
        "spellSlotHeader2": "4 Slots OOOO",
        "spellName0": "Ward",
        "spellHeader1": "=== 2nd LEVEL ===",
        "spellSlotHeader1": "2 Slots OO",
        "spellName1": "Mist",
    }
    text = _text(_cheat(tmp_path, sheets(fields)))
    assert "1st level 4 Slots OOOO" in text
    assert "2nd level 2 Slots OO" in text


@pytest.mark.parametrize(
    "fields",
    [
        {"spellHeader0": "=== Spells ===", "spellName0": "Ward"},
        {"spellHeader0": "=== CANTRIPS ===", "spellHeader0 ": "=== 1st LEVEL ==="},
        {"spellHeader0": "=== " + "long " * 3000 + "===", "spellName0": "Ward"},
    ],
)
def test_odd_spell_headings_still_build(tmp_path, sheets, fields):
    assert _cheat(tmp_path, sheets(fields)).is_file()


def test_casting_times_are_written_out(tmp_path, sheets):
    fields = {
        f"spell{column}{n}": value
        for n, time in enumerate(("1BA", "1m", "10m", "8h"))
        for column, value in (("Name", f"Spell{n}"), ("CastingTime", time))
    }
    text = _text(_cheat(tmp_path, sheets(fields)))
    assert "Prepared Spell Time" in text
    for said in ("Spell0 Bonus", "Spell1 1 min", "Spell2 10 min", "Spell3 8 hr"):
        assert said in text, said


def test_skill_marks_share_one_key(tmp_path, sheets):
    fields = {"Arcana": "+5", "ArcanaProf": "E", "History": "+1", "HistoryProf": "H"}
    text = _text(_cheat(tmp_path, sheets(fields)))
    for said in ("•• Arcana +5", "½ History +1", "•• expertise", "½ half"):
        assert said in text, said
    assert "• proficient" not in text.replace("••", "")


def test_a_species_heading_keeps_its_capitals(tmp_path, sheets):
    fields = {"FeaturesTraits1": "=== MARK OF HEALING HALFLING SPECIES TRAITS ===\n* Lucky • BR 28"}
    text = _text(_cheat(tmp_path, sheets(fields)))
    assert "Mark of Healing Halfling species traits: Lucky (BR 28)" in text
