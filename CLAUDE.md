# CLAUDE.md

`ddtools`: build and check D&D character documents from D&D Beyond sheets. Campaign repos
(made with `ddtools init`, or from
[dnd-campaign-template](https://github.com/modem7/dnd-campaign-template)) install it.
`docs/commands.md` has every command; `docs/playbooks.md` the playbooks.

## Rules

- **TDD.** Write the failing test first. `pytest`, `ruff check . && ruff format --check .`
  and `mypy` must pass before any push.
- **Tests use made-up characters** (`tests/conftest.py`, `make_campaign`) and
  `tests/fixtures/`. Never a real character's sheet, secrets or names, and never a call
  to D&D Beyond.
- **D&D Beyond is read-only.**
- **`ddtools.pdfstyle` values** set every campaign's look; a change there changes every
  PDF.
- **`ddtools init` never touches an edited file** (it compares with the hashes of what it
  wrote, in `.ddtools-init.yaml`), and the template repo follows its output: its daily "Sync from
  ddtools" workflow opens a PR when init changes. The CI check for this is informational.
- **The web page (`web/`)** sends nothing anywhere and asks no other host for anything.
  It has no money, ads or analytics, no "D&D" in its name and no Wizards logos, and keeps
  the "unofficial" footer. Run its browser test after changing it (CONTRIBUTING, Development).
- **Releases:** bump `__version__`, add a `CHANGELOG.md` section, merge, then run the
  Release workflow (Actions → Release → Run workflow) or push the tag `vX.Y.Z`.
- Never push to `master`: branch and open a PR.
- British English; short sentences; tables over long paragraphs.
