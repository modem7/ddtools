# ddtools

[![CI](https://github.com/modem7/ddtools/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/modem7/ddtools/actions/workflows/ci.yml)
[![Web page](https://github.com/modem7/ddtools/actions/workflows/pages.yml/badge.svg?branch=master)](https://ddsheets.modem7.com/)
[![Latest release](https://img.shields.io/github/v/release/modem7/ddtools)](https://github.com/modem7/ddtools/releases/latest)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![Licence: AGPL v3](https://img.shields.io/github/license/modem7/ddtools)](LICENSE)
[![Built with Claude](https://img.shields.io/badge/built%20with-Claude-D97757?logo=claude&logoColor=white)](https://claude.com/claude-code)

Build and check D&D character documents from a D&D Beyond sheet.

**[Make party workbooks and cheat sheets in your browser](https://ddsheets.modem7.com/)**,
with nothing to install and nothing uploaded.

## TL;DR

- Each character gets a **personal guide** (player only), a **party handout** (safe to
  share), a **DM brief** (DM only) and a **party workbook** (a fillable PDF).
- They're built from Python scripts into A4 PDFs, then **checked**:
  - **spoilers:** nothing from the character's `secrets.txt` reaches a party document;
  - **spells:** nothing the character can't cast yet, unless it's labelled with its level;
  - **layout:** golden baselines catch drift.
- It reads D&D Beyond (read-only) and never writes to it.
- **Want a campaign repo?** Use the template:
  [dnd-campaign-template](https://github.com/modem7/dnd-campaign-template). Its README
  walks you through it, with or without Claude.

## What it makes

The party workbook is a fillable PDF each player fills in (top row). The party handout
and the DM brief (bottom row) are from a made-up sample character.

<p align="center">
  <img src="docs/images/workbook-overview.png" alt="Workbook cover page with a three-step guide and progress tracker" width="45%">
  <img src="docs/images/workbook-form.png" alt="Workbook form page with tick boxes and fill-in fields" width="45%">
</p>

<p align="center">
  <img src="docs/images/party-handout.png" alt="Starter party handout with a prompt under each heading" width="45%">
  <img src="docs/images/dm-brief.png" alt="Starter DM brief" width="45%">
</p>

## In your browser

**<https://ddsheets.modem7.com/>** makes party workbooks and cheat sheets without
installing anything. 5E compatible.

1. On D&D Beyond, open each character and choose **Export to PDF**.
2. Add the PDFs to the page: your own, or the whole party's.
3. Optionally, say what the campaign is, what is not allowed and where you usually fight
   (used in the workbooks only).
4. Download one party workbook per character, with the name, player name and class filled
   in and the other sheets listed as teammates.
5. Download a cheat sheet per character, or everything as one zip.

| Document | What it takes from the sheets |
|---|---|
| Party workbook | Names, player name, species, class and level |
| Cheat sheet | One character's header (name, species, class, background), numbers, defences, attacks, spells, items, coins, and the names (not the wording) of actions and features |

Your sheets stay on your device: nothing you add is uploaded or sent anywhere. Backstory,
personality traits, allies and notes are never copied.

Unofficial. Not approved or endorsed by Wizards of the Coast.

## Build and check

<p align="center">
  <img src="docs/images/build-check.png" alt="ddtools build, then check passing, then check catching a leaked secret and a spell the character doesn't have yet" width="80%">
</p>

`check` reads the character's D&D Beyond sheet. In the second run, someone has written a
secret and a spell that isn't on the sheet into the party handout, and `check` flags both.

## Install

Python 3.12 or later. The DejaVu fonts the documents use come with the package.

```bash
pip install "ddtools @ git+https://github.com/modem7/ddtools.git@v0.5.0"
ddtools --version
```

Every command has `--help`: see [Commands](docs/commands.md).

## Start a campaign repo

1. `ddtools init my-campaign --owner <your GitHub name>`: the repo's files, filled in for
   you (see [`ddtools init`](docs/commands.md#ddtools-init)).
2. `cd my-campaign`, then `ddtools new-character "Name" --new-campaign "Campaign"`.
3. Set `dndbeyond_id` in `Name/character.yaml`, make the character **Public** on D&D
   Beyond, and run `ddtools fetch Name`.
4. `ddtools workbook Name`: fill in the PDF, then `ddtools import-workbook filled.pdf Name`.
5. Write the documents (`ddtools blueprints` says what each one holds), then
   `ddtools build Name` and `ddtools check Name`.

## Documentation

| Page | What's in it |
|---|---|
| [Commands](docs/commands.md) | Every command, what `ddtools init` writes, and a character's folder |
| [Playbooks](docs/playbooks.md) | Level-up, DM rulings, party changes, death, new campaigns, sending documents |
| [Plugins](docs/plugins.md) | Add your own commands and D&D Beyond text blocks |
| [Contributing](CONTRIBUTING.md) | Set up, test, build the web page and release |
| [Changelog](CHANGELOG.md) | What changed in each release |

## Code health

![desloppify scorecard](docs/images/scorecard.png)

Code health of ddtools 0.3.0, as scored by desloppify v1.0 (strict 78.6 of 100).

## Licence

[AGPL-3.0-or-later](LICENSE), with attribution terms in [NOTICE](NOTICE). Versions released before the change remain available under MIT.
