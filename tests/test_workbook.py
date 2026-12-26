# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""The party workbook, built by ddtools for any campaign."""

import pypdf
import pytest
import yaml
from reportlab.lib.units import mm

from ddtools import workbook as W
from ddtools.cli import main
from ddtools.config import load_character
from ddtools.lifecycle import new_character


@pytest.fixture
def mossy(tmp_path):
    d = new_character("Mossy Thistlewick", tmp_path, new_campaign="The Salt Road")
    cfg = d / "character.yaml"
    data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    data["party_summary"] = "Gnome Spores Druid. Forages mushrooms, feeds everyone"
    data["dndbeyond_id"] = 11111111
    data["campaign"]["facts"] = [{"label": "Rests", "text": "Standard"}]
    data["campaign"]["party"] = [
        {"name": "Ash Vale", "dndbeyond_id": 22222222, "summary": "Human Fighter"},
        {"name": "Bramble", "dndbeyond_id": 33333333, "summary": "Elf Rogue", "status": "gone"},
    ]
    cfg.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return d


def _text(pdf):
    return " ".join(" ".join(p.extract_text() for p in pypdf.PdfReader(pdf).pages).split())


def test_the_workbook_is_built_from_the_campaign(mossy):
    out = W.build_workbook(load_character(mossy))
    text = _text(out)
    assert "A workbook for your party" in text, "no audience given: a plain default"
    assert "Mossy Thistlewick" in text and "Gnome Spores Druid" in text
    assert "Ash Vale" in text and "Bramble" not in text, "a teammate who's gone isn't listed"
    assert "Rests Standard" in text
    assert "in a D&D 5e campaign." in text
    assert "Read all two D&D Beyond links" in text
    assert "Remember the" not in text and "Not allowed" not in text, "no campaign specifics"


def test_every_field_has_a_stable_versioned_name_and_its_label(mossy):
    out = W.build_workbook(load_character(mossy))
    fields = pypdf.PdfReader(out).get_fields()
    names = list(fields)
    assert names and all(n.startswith("v1.s") for n in names)
    assert len(names) == len(set(names))
    name = next(n for n in names if n.startswith("v1.s1.character-name"))
    assert fields[name].get("/TU") == "Character name"
    again = pypdf.PdfReader(W.build_workbook(load_character(mossy))).get_fields()
    assert list(again) == names, "the same workbook gets the same names"


def test_section_titles_are_plain_text(mossy):
    from ddtools.workbook_fields import SECTION_TITLES

    assert SECTION_TITLES[0] == "Start" and SECTION_TITLES[1] == "The Basics"
    assert SECTION_TITLES[5] == "Build & Levelling", "plain text, not markup"
    assert list(SECTION_TITLES) == list(range(14)), "the cover and sections 1 to 13, in order"

    from ddtools.workbook_import import answers_markdown

    fields = [{"name": "v1.s5.x", "section": 5, "label": "X", "kind": "text", "value": "y"}]
    ch = load_character(mossy)
    assert "## 5. Build & Levelling" in answers_markdown(ch, fields, "filled.pdf")


def test_section_titles_match_the_workbook_headings():
    import html

    from ddtools.workbook_fields import SECTION_TITLES

    assert {s.num: html.unescape(s.name) for s in W.SECTIONS} == {
        n: t for n, t in SECTION_TITLES.items() if n
    }


def test_importing_a_workbook_does_not_load_the_builder():
    import subprocess
    import sys

    code = "import sys, ddtools.workbook_import; sys.exit('ddtools.workbook' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_ddtools_workbook_writes_it(mossy, capsys):
    assert main(["workbook", str(mossy)]) == 0
    assert (mossy / "pdf" / W.FILE).exists()
    assert W.FILE in capsys.readouterr().out


def test_no_text_box_has_a_length_limit(mossy):
    reader = pypdf.PdfReader(W.build_workbook(load_character(mossy)))
    widgets = [a.get_object() for page in reader.pages for a in page.get("/Annots", [])]
    boxes = [w for w in widgets if w.get("/FT") == "/Tx"]
    assert boxes
    assert [w["/T"] for w in boxes if "/MaxLen" in w] == []


def _fills(page):
    """(left, bottom, right, top) of every block of colour painted on the page."""
    fills, path = [], []

    def visit(op, args, cm, tm):
        if op == b"re":
            x, y, w, h = (float(a) for a in args)
            left, bottom = x * cm[0] + cm[4], y * cm[3] + cm[5]
            xs, ys = (left, left + w * cm[0]), (bottom, bottom + h * cm[3])
            path.append((min(xs), min(ys), max(xs), max(ys)))
        elif op == b"f*":  # a table background; an answer box is filled and stroked ("B*")
            fills.extend(path)
            path.clear()
        elif op in (b"n", b"S", b"B", b"B*", b"f"):
            path.clear()

    page.extract_text(visitor_operand_before=visit)
    return fills


def _crowded(pdf, gap=1 * mm):
    """(page, box, colour block) wherever a callout touches or covers an answer box."""
    out = []
    for number, page in enumerate(pypdf.PdfReader(pdf).pages, 1):
        fills = _fills(page)
        for widget in (a.get_object() for a in page.get("/Annots", [])):
            if widget.get("/FT") != "/Tx":
                continue
            left, bottom, right, top = (float(v) for v in widget["/Rect"])
            out += [
                (number, widget["/T"], fill)
                for fill in fills
                if fill[0] < right and fill[2] > left
                and fill[1] < top + gap and fill[3] > bottom - gap
            ]  # fmt: skip
    return out


@pytest.mark.parametrize("attach", [False, True])
def test_no_callout_touches_an_answer_box(mossy, attach):
    out = mossy / "workbook.pdf"
    W.write_workbook(load_character(mossy), out, attach=attach)
    assert [(page, box) for page, box, _ in _crowded(out)] == []


@pytest.mark.parametrize("attach", [False, True])
def test_each_tick_box_heading_is_on_the_same_page_as_its_boxes(mossy, attach):
    out = mossy / "workbook.pdf"
    W.write_workbook(load_character(mossy), out, attach=attach)
    pages = pypdf.PdfReader(out).pages
    for heading, first in [
        ("In combat, I mostly want to", "v1.s4.deal-big-damage.0"),
        ("I find these hard", "v1.s4.knowing-what-to-say-in-party-chat.0"),
    ]:
        said = [n for n, page in enumerate(pages) if heading in page.extract_text()]
        ticked = [
            n
            for n, page in enumerate(pages)
            if first in [a.get_object().get("/T") for a in page.get("/Annots", [])]
        ]
        assert said == ticked, heading


@pytest.mark.parametrize("attach", [False, True])
def test_no_campaign_facts_means_no_campaign_facts_heading(mossy, attach):
    cfg = mossy / "character.yaml"
    data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    data["campaign"]["facts"] = []
    cfg.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    out = mossy / "workbook.pdf"
    W.write_workbook(load_character(mossy), out, attach=attach)
    assert "Campaign Facts" not in _text(out)
