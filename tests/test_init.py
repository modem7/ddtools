# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""ddtools init: a campaign repo with the repo standard, filled in for its owner."""

import hashlib
import re
from pathlib import Path

import yaml

from ddtools import __version__, init
from ddtools.cli import main
from ddtools.config import load_character  # noqa: F401  (the repo's characters load)

STANDARD = [
    ".github/settings.yml", ".github/CODEOWNERS", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/config.yml", ".github/workflows/autoassign.yml",
    ".github/workflows/ci.yml", ".github/workflows/dndbeyond-watch.yml", "renovate.json",
    ".editorconfig", ".gitattributes", ".gitignore", ".wakatime-project",
    ".claude/settings.json", "LICENSE", "CONTRIBUTING.md", "README.md", "CLAUDE.md",
    "requirements.txt", "archive/.gitkeep",
]  # fmt: skip


def _all_text(root):
    return "\n".join(p.read_text(encoding="utf-8") for p in root.rglob("*") if p.is_file())


def test_a_friends_repo_is_theirs(tmp_path, capsys):
    repo = tmp_path / "my-campaign"
    assert main(["init", str(repo), "--owner", "ash-vale"]) == 0
    for rel in STANDARD:
        assert (repo / rel).is_file(), rel
    assert (repo / ".github/CODEOWNERS").read_text().strip() == "* @ash-vale"
    assert "assignees: ash-vale" in (repo / ".github/workflows/autoassign.yml").read_text()
    settings = yaml.safe_load((repo / ".github/settings.yml").read_text())
    assert settings["repository"]["name"] == "my-campaign"
    assert settings["repository"]["private"] is True
    assert "_extends" not in settings, "no .github repo assumed"
    assert not (repo / ".github/FUNDING.yml").exists()
    assert "github.com/ash-vale/my-campaign/security" in (
        repo / ".github/ISSUE_TEMPLATE/config.yml").read_text()  # fmt: skip
    assert f"ddtools.git@v{__version__}" in (repo / "requirements.txt").read_text()
    text = _all_text(repo)
    assert "modem7" not in text.replace("github.com/modem7/ddtools", "").replace(
        "ghcr.io/modem7/tooling-docs-lint", ""
    ), "nothing of modem7's"
    assert not re.search(r"\{\{[A-Z_]+\}\}", text), "every placeholder is filled"
    assert "Copyright (c)" in (repo / "LICENSE").read_text() and "ash-vale" in (
        repo / "LICENSE").read_text()  # fmt: skip


def test_the_template_repo_options(tmp_path):
    repo = tmp_path / "dnd-campaign-template"
    assert main(["init", str(repo), "--owner", "modem7", "--public", "--template",
                 "--extends", "--funding", "modem7"]) == 0  # fmt: skip
    settings = yaml.safe_load((repo / ".github/settings.yml").read_text())
    assert settings["_extends"] == ".github"
    assert settings["repository"]["private"] is False
    assert settings["repository"]["is_template"] is True
    assert (repo / ".github/FUNDING.yml").read_text().strip() == "buy_me_a_coffee: modem7"
    assert "github>modem7/renovate-config" in (repo / "renovate.json").read_text()
    assert "labels" not in settings, "the shared .github repo carries the labels"
    assert (repo / ".github/workflows/docs-lint.yml").exists()
    assert ".desloppify/" in (repo / ".gitignore").read_text()
    assert "Alex Lane (modem7)" in (repo / "LICENSE").read_text()


def test_rerunning_fills_blanks_and_keeps_everything(tmp_path, capsys):
    repo = tmp_path / "my-campaign"
    repo.mkdir()
    (repo / "README.md").write_text("My own readme\n")
    assert main(["init", str(repo), "--owner", "ash-vale"]) == 0
    out = capsys.readouterr().out
    assert (repo / "README.md").read_text() == "My own readme\n"
    assert "Kept README.md" in out
    before = _all_text(repo)
    assert main(["init", str(repo), "--owner", "ash-vale"]) == 0
    assert _all_text(repo) == before, "the same values again change nothing"


def _template(tmp_path):
    repo = tmp_path / "copy-of-template"
    main(["init", str(repo), "--owner", "modem7", "--name", "dnd-campaign-template", "--public",
          "--template", "--extends", "--funding", "modem7"])  # fmt: skip
    return repo


def test_init_records_what_it_was_run_with(tmp_path):
    repo = _template(tmp_path)
    marker = yaml.safe_load((repo / ".ddtools-init.yaml").read_text())
    assert marker["owner"] == "modem7" and marker["name"] == "dnd-campaign-template"
    assert marker["template"] is True and marker["funding"] == "modem7"


def test_a_copied_template_becomes_the_friends(tmp_path, capsys):
    repo = _template(tmp_path)
    capsys.readouterr()
    assert main(["init", str(repo), "--owner", "ash-vale", "--name", "my-campaign"]) == 0
    out = capsys.readouterr().out
    assert (repo / ".github/CODEOWNERS").read_text().strip() == "* @ash-vale"
    settings = yaml.safe_load((repo / ".github/settings.yml").read_text())
    assert settings["repository"]["name"] == "my-campaign"
    assert "is_template" not in settings["repository"] and "_extends" not in settings
    assert not (repo / ".github/FUNDING.yml").exists(), "no funding asked for: removed"
    assert "config:recommended" in (repo / "renovate.json").read_text()
    assert "Updated .github/CODEOWNERS" in out and "Removed .github/FUNDING.yml" in out
    text = _all_text(repo)
    for public in ("github.com/modem7/ddtools", "github.com/modem7/dnd-campaign-template",
                   "ghcr.io/modem7/tooling-docs-lint"):  # fmt: skip
        text = text.replace(public, "")
    assert "modem7" not in text, "nothing of modem7's left"
    marker = yaml.safe_load((repo / ".ddtools-init.yaml").read_text())
    assert marker["owner"] == "ash-vale" and marker["template"] is False


def test_an_edited_file_is_never_replaced(tmp_path, capsys):
    repo = _template(tmp_path)
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nOur table meets on Fridays.\n")
    (repo / ".github/FUNDING.yml").write_text("buy_me_a_coffee: someone\n")
    capsys.readouterr()
    main(["init", str(repo), "--owner", "ash-vale", "--name", "my-campaign"])
    out = capsys.readouterr().out
    assert "Our table meets on Fridays." in readme.read_text()
    assert (repo / ".github/FUNDING.yml").read_text() == "buy_me_a_coffee: someone\n"
    assert "Kept README.md (edited)" in out and "Kept .github/FUNDING.yml (edited)" in out


def test_a_new_repo_builds_a_character(tmp_path, monkeypatch):
    repo = tmp_path / "my-campaign"
    main(["init", str(repo), "--owner", "ash-vale"])
    monkeypatch.chdir(repo)
    assert main(["new-character", "Mossy Thistlewick", "--new-campaign", "The Salt Road"]) == 0
    assert main(["build", str(repo / "Mossy_Thistlewick")]) == 0
    fixture = Path(__file__).parent / "fixtures" / "ddb_min.json"
    (repo / "Mossy_Thistlewick" / "snapshots" / "2026-01-01.json").write_text(fixture.read_text())
    assert main(["check", str(repo / "Mossy_Thistlewick")]) == 0


def _change_template(monkeypatch, **changes):
    """A later ddtools: the same template files with these rendered differently (None: gone)."""
    real = init._template_files

    def later():
        for rel, text in real():
            if rel not in changes:
                yield rel, text
            elif changes[rel] is not None:
                yield rel, changes[rel]

    monkeypatch.setattr(init, "_template_files", later)


def test_a_changed_template_reaches_an_untouched_file(tmp_path, monkeypatch):
    repo = _template(tmp_path)
    (repo / "CONTRIBUTING.md").write_text("Ours\n")
    _change_template(monkeypatch, **{"CLAUDE.md": "New rules\n", "CONTRIBUTING.md": "New\n"})
    done = init.init_repo(repo, "modem7", "dnd-campaign-template", public=True, template=True,
                          extends=True, funding="modem7")  # fmt: skip
    assert (repo / "CLAUDE.md").read_text() == "New rules\n"
    assert (repo / "CONTRIBUTING.md").read_text() == "Ours\n"
    assert done["updated"] == ["CLAUDE.md"] and done["edited"] == ["CONTRIBUTING.md"]


def test_a_dropped_template_file_goes_only_if_untouched(tmp_path, monkeypatch):
    repo = _template(tmp_path)
    (repo / "CONTRIBUTING.md").write_text("Ours\n")
    _change_template(monkeypatch, **{"CLAUDE.md": None, "CONTRIBUTING.md": None})
    main(["init", str(repo), "--owner", "ash-vale"])
    assert not (repo / "CLAUDE.md").exists()
    assert (repo / "CONTRIBUTING.md").read_text() == "Ours\n"


def test_an_edited_file_stays_edited_on_the_next_run(tmp_path, capsys):
    repo = _template(tmp_path)
    (repo / "CLAUDE.md").write_text("Ours\n")
    for _ in range(2):
        capsys.readouterr()
        main(["init", str(repo), "--owner", "ash-vale"])
        assert "Kept CLAUDE.md (edited)" in capsys.readouterr().out
    assert (repo / "CLAUDE.md").read_text() == "Ours\n"


def test_a_file_that_was_there_first_is_never_taken_over(tmp_path, monkeypatch):
    repo = tmp_path / "my-campaign"
    repo.mkdir()
    (repo / "CLAUDE.md").write_text("Mine\n")
    main(["init", str(repo), "--owner", "ash-vale"])
    _change_template(monkeypatch, **{"CLAUDE.md": None})
    main(["init", str(repo), "--owner", "ash-vale"])
    assert (repo / "CLAUDE.md").read_text() == "Mine\n"


def test_a_recorded_path_outside_the_repo_is_left_alone(tmp_path):
    repo = _template(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("keep me\n")
    marker = repo / ".ddtools-init.yaml"
    data = yaml.safe_load(marker.read_text())
    digest = hashlib.sha256(b"keep me\n").hexdigest()
    data["files"].update({"../outside.txt": digest, str(outside): digest})
    marker.write_text(yaml.safe_dump(data, sort_keys=False))
    (repo / ".git").mkdir()
    (repo / ".git/HEAD").write_text("keep me\n")
    data["files"][".git/HEAD"] = digest
    marker.write_text(yaml.safe_dump(data, sort_keys=False))
    main(["init", str(repo), "--owner", "ash-vale"])
    assert outside.read_text() == "keep me\n"
    assert (repo / ".git/HEAD").read_text() == "keep me\n"


def test_a_marker_without_hashes_still_updates_untouched_files(tmp_path):
    repo = _template(tmp_path)
    marker = repo / ".ddtools-init.yaml"
    data = yaml.safe_load(marker.read_text())
    del data["files"]
    marker.write_text(yaml.safe_dump(data, sort_keys=False))
    (repo / "CONTRIBUTING.md").write_text("Ours\n")
    main(["init", str(repo), "--owner", "ash-vale"])
    assert (repo / ".github/CODEOWNERS").read_text().strip() == "* @ash-vale"
    assert (repo / "CONTRIBUTING.md").read_text() == "Ours\n"


def test_undoing_an_edit_lets_the_file_follow_the_template_again(tmp_path, monkeypatch):
    repo = _template(tmp_path)
    original = (repo / "CLAUDE.md").read_text()
    (repo / "CLAUDE.md").write_text("Ours\n")
    main(["init", str(repo), "--owner", "ash-vale"])
    (repo / "CLAUDE.md").write_text(original)
    _change_template(monkeypatch, **{"CLAUDE.md": "New rules\n"})
    main(["init", str(repo), "--owner", "ash-vale"])
    assert (repo / "CLAUDE.md").read_text() == "New rules\n"
