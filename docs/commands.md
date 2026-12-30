# Commands

Every command has `--help`. `list`, `diff` and `watch` also take `--json`.

## Build and check

| Command | What it does |
|---|---|
| `ddtools build <dir> [--out DIR]` | Runs each document script listed in `<dir>/character.yaml`. Writes the PDFs (and a `.txt` copy of each) to `<dir>/pdf/`, or to `--out`. Stops at the first failing script, names it and prints its error. |
| `ddtools check <dir> [--pdf-dir DIR]` | Checks every `audience: party` document, reading the PDFs in `--pdf-dir` instead of `<dir>/pdf` if given. **Spoilers:** any entry from `secrets.txt`, ignoring case and curly quotes, even if it's split across lines. **Spells:** any spell not on the latest snapshot, unless its sentence has a level label ("at level 4", "(level 8+)"), it sits under a `future_sections` heading, or it's in `spell_ignore`. Exits 1 if it finds anything. |
| `ddtools preview <dir> [--pdf NAME] [--pages A-B]` | Renders pages to `tmp/preview-<name>.png` so the layout can be checked by eye. |
| `ddtools golden update <dir>` | Rebuilds and records a new golden baseline in `tests/golden/<dir>/`. Only use it when a change was intended, and commit it with that change. |
| `ddtools golden check <dir>` | Rebuilds and compares with the baseline. Exits 1 on any difference. |
| `ddtools golden capture <dir> --from-committed` | Records a baseline from the PDFs already in `<dir>/pdf/`, without rebuilding. |

## D&D Beyond

Characters must be set to **Public** on D&D Beyond (Character Settings → Character
Privacy).

| Command | What it does |
|---|---|
| `ddtools fetch <dir>` | Saves the sheet to `<dir>/snapshots/YYYY-MM-DD.json`. With a bare id or URL, it prints the sheet instead. |
| `ddtools summary <dir \| id \| url>` | Shows level, classes, stats, spells by source, options, feats, magic items and gold. Use it to check that the documents match the sheet. |
| `ddtools party <dir>` | Fetches every party member live, with name, level and classes. |
| `ddtools diff <dir> [old new]` | Shows what changed between the two latest snapshots, with the level-up checklist when the level changed. |
| `ddtools watch [dirs…] [--issue-dir DIR]` | Compares live sheets (the character's and the party's) with the committed snapshots and `party.json`. Exits 0 for no changes, 3 for changes, 1 for an error. Gold and consumables don't count as changes. |
| `ddtools sheet-text <dir>` | Writes the text for the sheet's description and notes fields to `<dir>/notes/dndbeyond-text.md`, from `<dir>/dndbeyond.yaml`. Allies come from the party list. Says which fields need pasting, lists `[blanks]`, and shows where the live sheet gives a secret away. Refuses, writing nothing, if the new text would give one away or a detail is over 50 characters. |

## Characters and campaigns

| Command | What it does |
|---|---|
| `ddtools new-character "Name" --new-campaign "Campaign"` | Creates `Name/` (spaces become underscores) with `character.yaml`, `secrets.txt`, notes and starter build scripts for every document. |
| `ddtools new-character "Name" --campaign-from <dir>` | The same, copying the campaign (facts, rules, party) from a character in the same campaign. The new character is dropped from their own party list. |
| `ddtools workbook <dir>` | Builds the party workbook: a fillable PDF each player fills in about their character. What's specific to the campaign comes from `character.yaml` (`campaign.facts`, `campaign.workbook`, `party_summary`). |
| `ddtools import-workbook <pdf> <dir>` | Reads a filled workbook: every answer goes into `notes/sources/workbook-answers.md`, and blanks in `character.yaml` (D&D Beyond id, class summary) are filled. Never overwrites: differences are listed. |
| `ddtools blueprints [name]` | Lists the blueprints, or prints one: what each document contains, and the rules learned so far. |
| `ddtools retire <dir> --reason death\|tpk\|retired\|campaign-end [--note "…"]` | Marks the character retired and writes `RETIRED.md` (unrevealed secrets, open DM questions). Moves the folder to `archive/`. |
| `ddtools list [--json]` | Lists active and archived characters. |
| `ddtools init <dir> --owner NAME [--name --public --template --extends --funding HANDLE]` | Makes a folder a campaign repo (see below). Safe to re-run: it never touches a file someone edited, and lists what it left alone. |

## `ddtools init`

It writes a campaign repo, filled in for its owner:

| File | What |
|---|---|
| `CLAUDE.md`, `README.md` | How to work in the repo, for people and for Claude |
| `requirements.txt` | `ddtools`, pinned to this version (Renovate proposes updates) |
| `.github/workflows/ci.yml` | Build, check and golden-compare every active character; secret scan |
| `.github/workflows/dndbeyond-watch.yml` | A daily `ddtools watch` that opens an issue when a sheet changes |
| `.github/` | Settings, CODEOWNERS, issue and PR templates, auto-assign |
| Others | `renovate.json`, `.editorconfig`, `.gitattributes`, `.gitignore`, `.claude/settings.json`, MIT licence, CONTRIBUTING |

It records what it was run with, and a hash of each file it wrote, in `.ddtools-init.yaml`.
Run it again with other values or a newer `ddtools`
(say, on your copy of the template repo) and it updates the files still exactly as it
wrote them, removes ones no longer wanted (FUNDING without `--funding`), and keeps
anything you edited. A repo set up before these hashes keeps a file whose template has
changed since.

Options: `--public` (default private), `--template` (a GitHub template repository),
`--extends` (`settings.yml` extends your `.github` repo), `--funding HANDLE` (a Buy Me a
Coffee link).

## A character's folder

| Path | What |
|---|---|
| `character.yaml` | Name, level, D&D Beyond id, the campaign (facts, rules, party) and the documents to build |
| `secrets.txt` | Words that must never reach the party. One per line; case-insensitive, whole words; `"quoted"` for an exact match |
| `src/` | One build script per document, using `ddtools.pdfstyle` |
| `notes/` | Decisions, rulings, open questions, sources |
| `snapshots/` | D&D Beyond sheets (`ddtools fetch`) and `party.json` |
| `pdf/` | The built documents |
