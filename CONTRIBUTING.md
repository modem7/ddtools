# Contributing

## Issues

- Search existing issues before opening a new one.
- Use the provided templates for bug reports and feature requests.

## Pull Requests

- Fork the repo and create your branch from `master`.
- Keep PRs focused: one change per PR.
- Write the test first, then the change (`pytest`).
- Tests use made-up characters and `tests/fixtures/`. Never a real character, and never a
  call to D&D Beyond.
- `ruff check .`, `ruff format --check .` and `mypy` must be clean.
- A change to `ddtools.pdfstyle` changes every campaign's PDFs: say so in the PR.
- Update `README.md`, `docs/` and `CHANGELOG.md` if needed.

## Code Style

- Follow the `.editorconfig` settings (LF line endings, UTF-8, trailing newline).
- Python 3.12+, and British English in anything a player reads.

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check . && ruff format --check .
mypy
```

- Tests use made-up characters (`tests/conftest.py`) and `tests/fixtures/`. They never
  call D&D Beyond.
- `ddtools.pdfstyle` values set the look of every document; changing one changes every
  campaign's PDFs, and their golden tests will say so.
- The web page is `web/`: plain HTML, CSS and JavaScript that runs `ddtools` in the
  browser with Pyodide. To build it and test it in a real browser (needs
  [uv](https://docs.astral.sh/uv/)), use a folder that does not exist yet:

  ```bash
  python3 web/assemble.py --out /tmp/site
  # once: the Chromium for the Playwright version test_browser.py pins
  uvx "playwright@$(sed -n 's/.*playwright==\([0-9.]*\).*/\1/p' web/tests/test_browser.py)" install chromium
  uv run --script web/tests/test_browser.py --site /tmp/site
  ```

  The Pages workflow does this on every pull request and publishes the page from `master`.
- The page's downloads are pinned with their hashes in `web/assets.json`. After changing a
  version there (Renovate's pull requests do), run `python3 web/assemble.py --refresh` and
  commit the result, or the build fails.
- To release: bump `__version__` in `src/ddtools/__init__.py`, add a `CHANGELOG.md`
  section and merge. Then either press **Run workflow** under Actions → Release, or push
  the tag `vX.Y.Z`. The release workflow tags master if needed, checks the tag matches
  and publishes the GitHub release with that section as its notes.
