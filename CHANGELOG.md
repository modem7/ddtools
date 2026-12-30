# Changelog

## 0.6.0

- **Changed:** `ddtools` is now licensed AGPL-3.0-or-later (it was MIT). Releases up to 0.5.0
  stay MIT.
- **Changed:** the README is shorter; commands, playbooks and plugins are in `docs/`.
- **Fixed:** `ddtools init` now updates an untouched file when the template text changes. It
  records a hash of each file it writes in `.ddtools-init.yaml`. A file that already differs
  in an older repo has no hash and is still left alone.
- **Added:** the web page's footer links to the source code and the campaign template on GitHub.

## 0.5.0

- **Added:** the web page makes a cheat sheet for each character from their exported
  sheet, and downloads every workbook and cheat sheet as one zip.
- **Fixed:** the workbook's example callouts no longer cover the bottom edge of the answer box
  above them.
- **Fixed:** the workbook no longer leaves a tick-box heading at the bottom of a page with its boxes
  on the next one.
- **Fixed:** the workbook no longer shows a "Campaign Facts" heading over an empty table when the
  campaign has no facts.

## 0.4.0

- **Added:** a web page, <https://ddsheets.modem7.com/>: add D&D Beyond PDF exports and
  download a prefilled party workbook for each character. It runs in your browser, and
  nothing you add is sent anywhere.
- **Fixed:** the text boxes in a built PDF no longer stop at 100 characters.
- **Changed:** `ddtools init` now matches `dnd-campaign-template`: it writes `docs-lint.yml` and
  the `.desloppify/` ignore, puts `_extends` first in `settings.yml` and leaves out the label list
  with `--extends`, and writes the licence holder "Alex Lane (modem7)" for owner `modem7`.
- **Fixed:** `ddtools init` now writes the short `.gitattributes`, with only the rules a campaign
  repo uses.

## 0.3.1

- **Changed:** `pypdf` is now `>=7,<8`, so projects can use pypdf 7 alongside ddtools.
- **Fixed:** a failed build in `ddtools golden check` or `golden update` now prints
  `error: Build failed in <script>:` on stderr, like `build`, instead of `Build failed in ...`
  on stdout. The 0.3.0 notes already said this. Scripts that read stdout for it need to read stderr.

- **Fixed:** repos made by `ddtools init` no longer tell you to install `fonts-dejavu-core`,
  and their CI no longer installs it. The fonts have come with the package since 0.3.0.
- **Fixed:** the README install line, the `--json` note, the `check --pdf-dir` flag and the
  must-pass checks (`mypy` was missing) now match the code.

## 0.3.0

- **Changed:** `config.is_gone(member)` is the one test for a teammate who has left; `Document.audience`
  is typed `Audience` (`private`, `party` or `dm`).
- **Fixed:** `ddtools preview --pages` with a bad value (`x`, `0`, `3-1`) is now a usage
  error (exit 2), not a traceback.
- **Changed:** the last per-command error handlers are gone: `main()` reports every
  `DdtoolsError` and `OSError` once, as `error: <message>` on stderr (exit code 1).
  Messages that used to go to stdout (bad snapshots, missing folders, `Build failed in ...`
  from `build` and `golden`, `sheet-text` problems, unknown blueprint) are now on stderr, so
  scripts that read stdout for them need to read stderr. A failed `build` reads
  `error: Build failed in <script>:` followed by the script's output. The `golden capture`
  usage message goes to stderr (still exit 2). `report.run_watch` raises `ConfigError`
  for a bad character folder instead of printing it.
- **Changed:** field names in a PDF now start from 1 for each `ddtools.pdfstyle.build()`, so
  building the same story twice gives the same names. `ddtools.pdfstyle.ensure_fonts()` is
  the (repeatable) font registration that importing the module runs.
- **Changed:** `ddtools build` deletes the old PDF before running a document's script, and
  reports "did not write" if the file is not there afterwards. Before, a script that
  failed after the PDF was last written left the old PDF in place; now it is removed.
- **Changed:** `ddtools.workbook.section_titles(ch)` is gone. The titles are
  `ddtools.workbook_fields.SECTION_TITLES`, so `import-workbook` no longer loads
  the PDF builder.
- **Changed:** `todo()`, the guidance-note box in the starter build scripts, is now
  `ddtools.pdfstyle.todo`, so the three starter scripts no longer define their own copy,
  and they use `level_updated_label` instead of `stamp`. The PDFs are the same. The
  `dnd-campaign-template` repo's copies change to match `ddtools init`.
- **Removed:** `ddtools.sheettext.status`. Use `field_status`.
- **Changed:** the secrets code (`Secret`, `SpoilerHit`, `clean`, `load_secrets`,
  `find_spoilers`) moved from `ddtools.checks` to a new `ddtools.secrets`, which imports no
  PDF code, so `sheettext` and `lifecycle` no longer load PDF rendering. A missing secrets
  file, or a folder named `secrets.txt`, now means no secrets everywhere (one
  `load_character_secrets` helper). Import them from `ddtools.secrets`.
- **Changed:** typing pass. Every public path parameter is a `PathLike`; `SheetDiff` and
  `PartyMember` are `TypedDict`s; the package ships `py.typed`; CI runs mypy.
- **Changed:** `load_character` checks each `documents:` entry (known fields, text and list
  types, and a `script` that stays inside the character folder) and the `retired:` block,
  and raises `ConfigError` naming the entry, not a `TypeError`. `add_party_member` raises
  `ConfigError` for an entry without a name, not a `KeyError`.
- **Changed:** `DuplicateCommandError` is a `DdtoolsError` (still a `ValueError`).
- **Fixed:** `watch` reports a sheet with an unexpected shape, or a bad `party.json`, in its
  errors list instead of raising.
- **Changed:** `ddtools.workbook` no longer re-exports the `ddtools.pdfstyle` names it
  imported (`A4`, `EMBER`, `FIELD_BG`, `HEAD_BG`, `INK`, `NOTE_BG`, `RULE`, `FontsMissing`,
  `Paragraph`, `Preformatted`, `SimpleDocTemplate`, `TTFont`, `TableStyle`, `bullet`,
  `mono`, `smallb`, `make_footer`). Import them from `ddtools.pdfstyle` instead.
- **Changed:** `sheet-text` and `workbook` report a corrupt snapshot, a bad
  `dndbeyond.yaml` or missing fonts as a message (exit code 1), not a traceback.

- **Changed:** the runtime dependencies now have version bounds: at least the versions
  ddtools is tested with, and below the next major version.

  | Package | Range |
  |---|---|
  | pillow | `>=13.0.0,<14` |
  | pypdf | `>=6.21.4,<7` |
  | pypdfium2 | `>=5.14.0,<6` |
  | PyYAML | `>=6.0.3,<7` |
  | reportlab | `>=5.1.0,<6` |

- **Changed:** the text of `summary`, `diff` and `watch` is now made in `ddtools.report`,
  and `golden`'s capture and check runs are `ddtools.golden.record_character` and
  `check_character`. `cli.py` only parses and dispatches. The output is unchanged.

- **Changed:** the DejaVu fonts now come with the package, so `fonts-dejavu-core` no
  longer needs installing. `DDTOOLS_FONT_DIR` still overrides them.
- **Changed:** `retire` and `import-workbook` are all or nothing. If a write or the move
  fails, `character.yaml`, `RETIRED.md` and the answers file go back to how they were.
- **Changed:** ddtools' errors share one base, `ddtools.errors.DdtoolsError`. A missing
  character folder, a bad snapshot or baseline file, a party member with no name or
  `dndbeyond_id`, or a missing workbook PDF now gives a message naming the file, not a
  traceback. A party member's `name` must be text: write `name: "1984"` (or `"No"`) in
  quotes, or `load_character` reports which `campaign.party` entry is wrong.
- **Changed:** clearer names in `ddtools.config` for build scripts. The old names still
  work, so existing build scripts need no change, but they now warn with
  `DeprecationWarning` and name the function that replaces them.

  | Old | New |
  |---|---|
  | `stamp(ch)` | `level_updated_label(ch)` |
  | `date_stamp(ch)` | `updated_label(ch)` |
  | `present(ch, name)` | `is_present(ch, name)` |

  The old names are removed in 1.0.

- **New:** `ddtools.config.output_dir(ch)` gives the output folder without creating it.
  `output_path` still creates it.
- **Changed:** parameters called `dir` or `ch_dir` are now `char_dir`. This only matters
  if you pass them by keyword: `load_character`, `build_character`, `retire`,
  `import_workbook`, `set_top_level`, `set_party_fields`, `add_party_member` and
  `sheettext.load_source`.
- **Changed:** `ddtools.workbook` is split into one function per section. The workbook
  PDF is the same. `ddtools.workbook_fields.SECTION_TITLES` gives the section titles,
  and `ddtools.workbook_fields` has the field names (`field_key`, `section_of`) for the
  workbook and `import-workbook`. `field_key` now takes the section too:
  `field_key(section, label)`. It still imports from `ddtools.workbook`. `TITLES`,
  `VERSION`, `field`, `ticks`, `section` and `prompts` are gone from `ddtools.workbook`.
- **Fixed:** a plugin command named like a built-in one (say `build`) no longer stops
  every command with an argparse error. It is skipped with a warning, as is a name an
  earlier plugin already took. The first one wins, and the rest of the plugin loads.
  Before, a clash between two plugins was skipped without a word.
- **New:** `ddtools.registry` holds the command list. `Registry` has `register`,
  `unregister`, `lookup` and `reset`; `COMMANDS` is the one `ddtools` uses.
  `ddtools.cli.command` still works, and `ddtools.cli.unregister` removes a command.
  Registering a taken name directly raises `DuplicateCommandError`.
- **Changed:** `ddtools.plugins` no longer imports `ddtools.cli`. The private
  `ddtools.cli._COMMANDS` list is gone; use `ddtools.registry.COMMANDS`.

## 0.2.0

The first public release.

- **Commands:** `build`, `check`, `preview`, `golden` (`update`, `check`, `capture`),
  `fetch`, `summary`, `party`, `diff`, `watch`, `sheet-text`, `new-character`, `retire`,
  `list`.
- **New:** `ddtools workbook` builds the party workbook for any campaign, from
  `character.yaml`. Form fields have stable, versioned names (`v1.s<section>.<label>`).
- **New:** `ddtools import-workbook` reads a filled workbook into the notes and fills
  blanks in `character.yaml`. It never overwrites.
- **New:** `ddtools blueprints` prints what each document contains, and the rules learned
  so far.
- **New:** `ddtools init` makes a folder a campaign repo, filled in for its owner. Run on
  a copy of the template repo, it makes the copy yours: files still exactly as the
  template had them follow your name; anything edited is kept.
- **New:** plugins. The `ddtools.plugins` entry-point group can add commands and
  D&D Beyond text blocks.
- New characters get the party workbook, and the character template ships inside the
  package.
