# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter

from ddtools.errors import DdtoolsError
from ddtools.sheetpdf import NotASheet, read_sheet
from sheet_fixture import make_sheet


def test_reads_name_class_and_level(tmp_path):
    path = make_sheet(tmp_path / "ash.pdf", **{"CLASS  LEVEL": " Warlock 2 / Sorcerer 1 "})

    sheet = read_sheet(path, "ash.pdf")

    assert sheet.name == "Ash Vale"
    assert sheet.player == "Sam"
    assert sheet.species == "Human"
    assert sheet.classes == "Warlock 2 / Sorcerer 1"
    assert sheet.level == 3


def test_reads_an_open_binary_file(tmp_path):
    data = make_sheet(tmp_path / "ash.pdf").read_bytes()

    assert read_sheet(BytesIO(data), "ash.pdf").name == "Ash Vale"


def test_keeps_field_names_as_written_and_leaves_out_empty_and_off(tmp_path):
    path = make_sheet(
        tmp_path / "ash.pdf", **{"DEXmod ": " +2 ", "Stealth ": "  ", "Check": "/Off"}
    )

    fields = read_sheet(path, "ash.pdf").fields

    assert fields["DEXmod "] == "+2"
    assert "Stealth " not in fields
    assert "Check" not in fields


def test_keeps_accents_and_markup_characters_as_typed(tmp_path):
    path = make_sheet(tmp_path / "zoe.pdf", CharacterName="Zoë <the> & Co", RACE="Fée")

    sheet = read_sheet(path, "zoe.pdf")

    assert (sheet.name, sheet.species) == ("Zoë <the> & Co", "Fée")


def test_fixture_has_no_acroform_root(tmp_path):
    reader = PdfReader(make_sheet(tmp_path / "ash.pdf"))

    assert "/AcroForm" not in reader.trailer["/Root"]
    assert reader.get_fields() is None
    assert len(reader.pages) > 1


def test_blank_player_and_species_are_empty_strings(tmp_path):
    path = make_sheet(tmp_path / "ash.pdf", **{"PLAYER NAME": "", "RACE": "  "})

    sheet = read_sheet(path, "ash.pdf")

    assert (sheet.player, sheet.species) == ("", "")


@pytest.mark.parametrize("field", ["CharacterName", "CLASS  LEVEL"])
def test_a_pdf_without_the_fields_is_refused(tmp_path, field):
    path = make_sheet(tmp_path / "other.pdf", **{field: ""})

    with pytest.raises(NotASheet, match="other.pdf"):
        read_sheet(path, "other.pdf")


def test_a_pdf_with_no_widgets_is_refused(two_page_pdf):
    with pytest.raises(NotASheet, match="two.pdf"):
        read_sheet(two_page_pdf, "two.pdf")


@pytest.mark.parametrize("data", [b"", b"just some text", b"%PDF-1.7\nnot really"])
def test_bytes_that_are_not_a_pdf_are_refused(data):
    with pytest.raises(NotASheet, match="notes.txt"):
        read_sheet(BytesIO(data), "notes.txt")


def test_a_truncated_export_is_refused(tmp_path):
    data = make_sheet(tmp_path / "ash.pdf").read_bytes()

    with pytest.raises(NotASheet, match="cut.pdf"):
        read_sheet(BytesIO(data[: len(data) // 3]), "cut.pdf")


@pytest.mark.parametrize("password", ["secret", ""])
def test_an_encrypted_pdf_is_refused(tmp_path, password):
    writer = PdfWriter(clone_from=make_sheet(tmp_path / "ash.pdf"))
    writer.encrypt(password, owner_password="owner", algorithm="RC4-128")
    locked = tmp_path / "locked.pdf"
    writer.write(locked)

    with pytest.raises(NotASheet, match="locked.pdf"):
        read_sheet(locked, "locked.pdf")


def test_a_read_error_from_damaged_contents_is_refused(tmp_path, monkeypatch):
    path = make_sheet(tmp_path / "ash.pdf")

    def bad_seek(stream):
        raise OSError(22, "Invalid argument")

    monkeypatch.setattr("ddtools.sheetpdf.PdfReader", bad_seek)

    with pytest.raises(NotASheet, match="ash.pdf"):
        read_sheet(path, "ash.pdf")


def test_not_a_sheet_is_a_ddtools_error():
    assert issubclass(NotASheet, DdtoolsError)


def test_a_missing_file_is_not_reported_as_a_bad_sheet(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_sheet(tmp_path / "nowhere.pdf", "nowhere.pdf")
