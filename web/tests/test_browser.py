# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)

# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.66.1", "pypdf==7.4.2", "reportlab==5.2.0"]
# ///
"""The assembled site in a real browser, with real Pyodide under the page's CSP.

    uv run --script web/tests/test_browser.py --site DIR

DIR is a folder that web/assemble.py wrote. It is served on 127.0.0.1 for the run. All
the sheets are made up.
"""

import argparse
import functools
import sys
import tempfile
import threading
import unittest
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

from playwright.sync_api import expect, sync_playwright  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from sheet_fixture import STATS, make_sheet  # noqa: E402

READY_MS = 180_000
# Shown as typed, on the page and in the PDF: never read as markup.
ODD_NAME = "Zoë <img src=x onerror=alert(1)> & Co"


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".wasm": "application/wasm",
    }

    def log_message(self, *args):
        pass


def _values(pdf):
    """The workbook's box values, by their labels."""
    fields = PdfReader(pdf).get_fields()
    return {str(f.get("/TU")): str(f.get("/V", "")) for f in fields.values()}


def _text(pdf):
    return " ".join(" ".join(p.extract_text() for p in PdfReader(pdf).pages).split())


class Page(unittest.TestCase):
    site = None  # set by main()

    @classmethod
    def setUpClass(cls):
        handler = functools.partial(Handler, directory=str(cls.site))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name)
        cls.ash = str(make_sheet(cls.tmp / "ash.pdf"))
        cls.bram = str(
            make_sheet(
                cls.tmp / "bram.pdf",
                **{"CharacterName": "Bramble Reed", "RACE": "Elf", "CLASS  LEVEL": "Rogue 4"},
            )
        )
        cls.odd = str(make_sheet(cls.tmp / "odd.pdf", CharacterName=ODD_NAME, RACE=""))
        cls.bad = cls.tmp / "notes.pdf"
        cls.bad.write_text("Not a PDF at all.")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        context = self.browser.new_context(accept_downloads=True)
        self.addCleanup(context.close)
        self.requests, self.problems = [], []
        context.on("request", lambda request: self.requests.append(request.url))
        self.page = context.new_page()
        self.page.on("pageerror", lambda error: self.problems.append(str(error)))
        self.page.on(
            "console",
            lambda m: self.problems.append(m.text) if m.type == "error" else None,
        )
        self.page.on("dialog", lambda d: (self.problems.append(d.message), d.dismiss()))
        self.page.goto(self.base)
        expect(self.page.locator("body")).to_have_attribute("data-ready", "true", timeout=READY_MS)

    def tearDown(self):
        elsewhere = [u for u in self.requests if not u.startswith((self.base, "blob:"))]
        self.assertEqual(elsewhere, [], "the page asked another origin for something")
        self.assertEqual(self.problems, [])

    def add(self, *files):
        self.page.set_input_files("#files", [str(f) for f in files])

    def saved(self, button):
        with self.page.expect_download(timeout=READY_MS) as info:
            self.page.get_by_role("button", name=button, exact=True).click()
        path = self.tmp / info.value.suggested_filename
        info.value.save_as(path)
        return path

    def download(self, name, kind="workbook"):
        path = self.saved(f"Download {kind} for {name}")
        self.assertEqual(path.read_bytes()[:5], b"%PDF-")
        return path

    def test_a_cheat_sheet_and_everything_at_once(self):
        stats = str(make_sheet(self.tmp / "stats.pdf", **STATS))
        self.add(stats, self.bram)
        expect(self.page.locator("#sheets li")).to_have_count(2, timeout=READY_MS)
        out = self.download("Ash Vale", "cheat sheet")
        self.assertEqual(out.name, "Ash_Vale_Cheat_Sheet.pdf")
        self.assertIn("Longsword", _text(out))

        out = self.saved("Download all (zip)")
        self.assertEqual(out.name, "ddsheets.zip")
        with zipfile.ZipFile(out) as archive:
            self.assertEqual(len(archive.namelist()), 4)

    def test_two_sheets_and_a_bad_file_give_a_prefilled_workbook(self):
        self.add(self.ash, self.bram, self.bad)
        rows = self.page.locator("#sheets li")
        expect(rows).to_have_count(2, timeout=READY_MS)
        expect(rows.nth(0)).to_contain_text("Ash Vale")
        expect(rows.nth(0)).to_contain_text("Human, Fighter 3, level 3")
        expect(rows.nth(1)).to_contain_text("Elf, Rogue 4, level 4")
        errors = self.page.locator("#errors li")
        expect(errors).to_have_count(1)
        expect(errors).to_contain_text("notes.pdf")

        self.page.get_by_label("Campaign line").fill("The Sunless Road, Fridays")
        self.page.get_by_label("What is not allowed").fill("No flying familiars")
        self.page.get_by_label("Where the party usually fights").fill("Narrow sewer tunnels")
        out = self.download("Ash Vale")
        self.assertEqual(out.name, "Ash_Vale_Workbook.pdf")
        self.assertEqual(_values(out)["Character name"], "Ash Vale")
        text = _text(out)
        for said in (
            "Bramble Reed Elf, Rogue 4",
            "The Sunless Road",
            "No flying familiars",
            "Narrow sewer tunnels",
        ):
            self.assertIn(said, text)

    def test_text_from_a_sheet_is_shown_as_typed_and_a_lone_sheet_builds(self):
        self.add(self.ash, self.odd)
        rows = self.page.locator("#sheets li")
        expect(rows).to_have_count(2, timeout=READY_MS)
        expect(rows.nth(1)).to_contain_text(ODD_NAME)
        expect(self.page.locator("#sheets img, #downloads img")).to_have_count(0)

        self.page.get_by_role("button", name="Remove Ash Vale").click()
        expect(rows).to_have_count(1)
        out = self.download(ODD_NAME)
        self.assertEqual(_values(out)["Character name"], ODD_NAME)
        self.assertNotIn("Ash Vale", _text(out))

    def test_the_same_sheet_twice_is_told_apart(self):
        self.add(self.ash)
        rows = self.page.locator("#sheets li")
        expect(rows).to_have_count(1, timeout=READY_MS)
        self.add(self.ash)
        expect(rows).to_have_count(2)
        names = []
        for n in (1, 2):
            expect(rows.nth(n - 1)).to_contain_text(f"Ash Vale ({n})")
            names.append(self.download(f"Ash Vale ({n})").name)
        self.assertEqual(names, ["Ash_Vale_Workbook.pdf", "Ash_Vale_2_Workbook.pdf"])

        self.page.get_by_role("button", name="Remove Ash Vale (2)").click()
        expect(self.page.get_by_role("button", name="Remove Ash Vale", exact=True)).to_have_count(1)

    def test_an_error_stays_while_more_files_wait(self):
        held = []
        self.page.route("**/ddtools.zip", held.append)  # holds the page short of ready
        with self.page.expect_request("**/ddtools.zip"):
            self.page.reload()
        self.add(self.bad)
        self.add(self.ash)
        held[0].continue_()
        expect(self.page.locator("#sheets li")).to_have_count(1, timeout=READY_MS)
        errors = self.page.locator("#errors li")
        expect(errors).to_have_count(1)
        expect(errors).to_contain_text("notes.pdf")

        self.add(self.bram)  # nothing was waiting, so the old error goes
        expect(self.page.locator("#sheets li")).to_have_count(2)
        expect(errors).to_have_count(0)

    def test_the_download_section_says_what_a_build_is_doing(self):
        self.add(self.ash)
        expect(self.page.locator("#sheets li")).to_have_count(1, timeout=READY_MS)
        section = self.page.get_by_role("region", name="Download")
        self.download("Ash Vale")
        expect(section.get_by_role("status")).to_have_text("Ash_Vale_Workbook.pdf downloaded.")

        self.page.evaluate("() => { python.build = () => { throw new Error('made up'); }; }")
        section.get_by_role("button", name="Download workbook for Ash Vale").click()
        expect(section.get_by_role("alert")).to_contain_text(
            "The workbook for Ash Vale could not be built."
        )
        self.assertEqual(len(self.problems), 1, self.problems)  # the logged error
        self.problems.clear()

    def test_removing_a_sheet_as_its_build_starts_clears_the_status(self):
        self.add(self.ash)
        expect(self.page.locator("#sheets li")).to_have_count(1, timeout=READY_MS)
        # Both clicks in one task, so Remove lands before the build begins.
        self.page.evaluate(
            """() => {
                document.querySelector("#downloads button").click();
                document.querySelector("#sheets button").click();
            }"""
        )
        expect(self.page.locator("#sheets li")).to_have_count(0)
        expect(self.page.locator("#download-status")).to_have_text("")

    def test_dropped_files_are_added_and_boxes_are_limited(self):
        data = list(Path(self.ash).read_bytes())
        transfer = self.page.evaluate_handle(
            """(data) => {
                const transfer = new DataTransfer();
                transfer.items.add(new File([new Uint8Array(data)], "ash.pdf"));
                return transfer;
            }""",
            data,
        )
        self.page.dispatch_event("#drop", "drop", {"dataTransfer": transfer})
        expect(self.page.locator("#sheets li")).to_have_count(1, timeout=READY_MS)
        for label, limit in (
            ("Campaign line", "200"),
            ("What is not allowed", "600"),
            ("Where the party usually fights", "200"),
        ):
            expect(self.page.get_by_label(label)).to_have_attribute("maxlength", limit)

    def test_dark_first_and_the_theme_is_remembered(self):
        root = self.page.locator("html")
        expect(root).to_have_attribute("data-theme", "dark")
        self.page.get_by_role("button", name="Light theme").click()
        expect(root).to_have_attribute("data-theme", "light")
        self.page.reload()
        expect(root).to_have_attribute("data-theme", "light")
        expect(self.page.locator("body")).to_have_attribute("data-ready", "true", timeout=READY_MS)

    def test_the_footer_links_to_the_code_and_the_template(self):
        footer = self.page.locator("footer")
        links = (("Source code", "ddtools"), ("Campaign template", "dnd-campaign-template"))
        for name, repo in links:
            link = footer.get_by_role("link", name=name, exact=True)
            expect(link).to_have_attribute("href", f"https://github.com/modem7/{repo}")
        expect(footer.locator("a svg")).to_have_count(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--site", required=True, type=Path, help="folder that web/assemble.py wrote"
    )
    args, rest = parser.parse_known_args()
    if not (args.site / "pyodide" / "wheels.json").is_file():
        parser.error(f"{args.site} is not an assembled site")
    Page.site = args.site.resolve()
    unittest.main(argv=[sys.argv[0], *rest], verbosity=2)


if __name__ == "__main__":
    main()
