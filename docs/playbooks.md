# Playbooks

## Level-up

Usually triggered by the daily watch's `dndbeyond-sync` issue.

1. `ddtools fetch <dir>`, then `ddtools diff <dir>`: read the checklist it prints.
2. Update the cheat sheet (current level only), the handout's "What They Can Do for You
   Right Now" and "Coming Soon", the DM brief's numbers and level plan, and the guide's
   level table.
3. Bump `level` and `updated` in `character.yaml`.
4. If the party's levels changed, also run
   `ddtools party <dir> --json > <dir>/snapshots/party.json`.
5. Run **Before sending a document**, then open a PR whose body says `Closes #<issue>`.

## New DM ruling

1. Add it to `campaign.rules` in `character.yaml` (`status: confirmed` or `open`; use
   `show_in` to keep a row out of a document), and quote the DM in `notes/rulings.md`.
2. Update any section that relied on the old assumption (search the `.txt` copies).
3. Run **Before sending a document**.

## When the party changes

1. Someone leaves: set their `status: gone` in `campaign.party`. They drop off the
   workbook, the allies text and `watch`.
2. Someone joins: add them to `campaign.party` with their `dndbeyond_id`, then run
   `ddtools party <dir> --json > <dir>/snapshots/party.json`.
3. Update the documents that name teammates, then run **Before sending a document**.

## Character death or TPK

1. `ddtools retire <dir> --reason death --note "How it happened"`.
2. Read `archive/<dir>/RETIRED.md`: unrevealed secrets and open questions are story
   threads the next character can pick up.
3. `ddtools new-character "New Name" --campaign-from archive/<dir>` (same campaign).
4. Set `dndbeyond_id`, run `ddtools fetch`, and write the documents following the
   blueprints (`ddtools blueprints`).
5. Tell the party: their handouts and the workbook may mention the old character.

## New campaign

1. `ddtools new-character "Name" --new-campaign "Campaign"`.
2. Fill in `campaign.facts`, `campaign.rules` and `campaign.party` in `character.yaml`, and
   put the DM's campaign guide in `reference/`.
3. For the workbook, fill in `campaign.workbook` (who it's for, the campaign line, what's
   not allowed, an example place, combat notes), then `ddtools workbook <dir>`.

## D&D Beyond text

The party can read the D&D Beyond sheet, so its description and notes follow the same
rules as a party document.

1. Change the text in `<dir>/dndbeyond.yaml`. A new teammate needs a line under `allies:`.
2. `ddtools fetch <dir>`, so the comparison uses today's sheet.
3. `ddtools sheet-text <dir>`. If it refuses, it names the field and the word: reword it.
4. Open `<dir>/notes/dndbeyond-text.md`. Paste each field marked **needs updating** or
   **missing** into D&D Beyond (Description tab, then Notes). Leave the rest.
5. Done when: `ddtools fetch <dir>`, then `ddtools sheet-text <dir>`, shows every field as
   **up to date** or **leave as is**.

## Before sending a document

1. `ddtools build <dir>` and `ddtools check <dir>`.
2. `ddtools preview <dir>`, and look at every page.
3. Reread every party document as a teammate would: could anything hint at a secret?
4. If the change was intended, run `ddtools golden update <dir>` and commit it with the
   change.
