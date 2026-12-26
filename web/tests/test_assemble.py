# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Alex Lane (modem7)
"""Tests for web/assemble.py. No network: assets are file:// URLs."""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB))

import assemble  # noqa: E402

DATA = b"made-up asset"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


@pytest.fixture
def source(tmp_path):
    return _put(tmp_path / "source.bin", DATA)


def _asset(source, dest, data=DATA):
    return {"url": source.as_uri(), "sha256": _sha(data), "dest": dest}


def test_a_good_asset_is_written(tmp_path, source):
    assemble.fetch(_asset(source, "sub/file.bin"), tmp_path / "out")
    assert (tmp_path / "out" / "sub" / "file.bin").read_bytes() == DATA


def test_a_wrong_hash_writes_nothing(tmp_path, source):
    out, cache = tmp_path / "out", tmp_path / "cache"
    with pytest.raises(ValueError, match="hash mismatch"):
        assemble.fetch(_asset(source, "file.bin", b"something else"), out, cache)
    assert not (out / "file.bin").exists()
    assert list(cache.glob("*")) == []


@pytest.mark.parametrize("dest", ["../escaped.bin", "sub/../../escaped.bin", "absolute", "."])
def test_a_dest_outside_the_folder_is_refused(tmp_path, source, dest):
    if dest == "absolute":
        dest = str(tmp_path / "escaped.bin")
    with pytest.raises(ValueError, match="outside"):
        assemble.fetch(_asset(source, dest), tmp_path / "out")
    assert not (tmp_path / "escaped.bin").exists()


def test_the_cache_is_used_and_a_damaged_copy_is_replaced(tmp_path, source):
    out, cache = tmp_path / "out", tmp_path / "cache"
    asset = _asset(source, "file.bin")
    assemble.fetch(asset, out, cache)
    source.unlink()
    assemble.fetch(asset, out, cache)
    source.write_bytes(DATA)
    (cache / asset["sha256"]).write_bytes(b"damaged")
    assemble.fetch(asset, out, cache)
    assert (out / "file.bin").read_bytes() == DATA
    assert (cache / asset["sha256"]).read_bytes() == DATA


def test_the_site_holds_the_page_the_package_and_the_wheel_list(tmp_path, source):
    assets = tmp_path / "assets.json"
    assets.write_text(json.dumps([_asset(source, "pyodide/made_up-1.0-py3-none-any.whl")]))
    out = tmp_path / "out"
    assemble.assemble(out, assets=assets)
    for name in ("index.html", "app.js", "style.css", "favicon.svg"):
        assert (out / name).read_bytes() == (WEB / name).read_bytes()
    wheels = json.loads((out / "pyodide" / "wheels.json").read_text())
    assert wheels == ["made_up-1.0-py3-none-any.whl"]
    with zipfile.ZipFile(out / "ddtools.zip") as package:
        names = package.namelist()
    assert "ddtools/webapp.py" in names
    assert "ddtools/fonts/DejaVuSans.ttf" in names
    assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc")]


def test_every_pinned_asset_is_well_formed():
    for asset in json.loads((WEB / "assets.json").read_text()):
        assert asset["url"].startswith("https://")
        assert len(asset["sha256"]) == 64
        assert asset["dest"] == f"pyodide/{asset['url'].rsplit('/', 1)[1]}"


@pytest.fixture
def bumped(tmp_path):
    """assets.json as a version bump leaves it: stale wheel names, paths and hashes."""
    full = tmp_path / "pyodide" / "v2.0.0" / "full"
    old = (tmp_path / "pyodide" / "v1.0.0" / "full").as_uri()
    _put(full / "pyodide.js", b"new js")
    lock = {"pillow": {"file_name": "pillow-5.0-py3-none-any.whl", "sha256": "from-lock"}}
    _put(full / "pyodide-lock.json", json.dumps({"packages": lock}).encode())
    _put(tmp_path / "other.bin", b"other")

    def write(pypdf="9.0"):
        name = f"pypdf-{pypdf}-py3-none-any.whl"
        rows = [
            (f"{full.as_uri()}/pyodide.js", "pyodide/pyodide.js"),
            (f"{old}/pillow-4.0-py3-none-any.whl", "pyodide/pillow-4.0-py3-none-any.whl"),
            (f"https://example.com/old/{name}", "pyodide/pypdf-1.0-py3-none-any.whl"),
            ((tmp_path / "other.bin").as_uri(), "other.bin"),
        ]
        path = tmp_path / "assets.json"
        path.write_text(json.dumps([{"url": u, "sha256": "stale", "dest": d} for u, d in rows]))
        return path

    wheel = {
        "filename": "pypdf-9.0-py3-none-any.whl",
        "url": "https://example.com/new/pypdf-9.0-py3-none-any.whl",
        "digests": {"sha256": "from-pypi"},
    }
    _put(tmp_path / "pypi" / "pypdf" / "9.0" / "json", json.dumps({"urls": [wheel]}).encode())
    return write, full.as_uri(), (tmp_path / "pypi").as_uri()


def test_refresh_rewrites_urls_dests_and_hashes(tmp_path, bumped):
    write, pyodide, pypi = bumped
    path = write()
    assemble.refresh(path, pypi)
    pillow, pypdf = "pillow-5.0-py3-none-any.whl", "pypdf-9.0-py3-none-any.whl"
    assert [tuple(a.values()) for a in json.loads(path.read_text())] == [
        (f"{pyodide}/pyodide.js", _sha(b"new js"), "pyodide/pyodide.js"),
        (f"{pyodide}/{pillow}", "from-lock", f"pyodide/{pillow}"),
        (f"https://example.com/new/{pypdf}", "from-pypi", f"pyodide/{pypdf}"),
        # No version moves this one, so changed bytes must still be refused.
        ((tmp_path / "other.bin").as_uri(), "stale", "other.bin"),
    ]


def test_a_failed_refresh_leaves_the_file_alone(bumped):
    write, _, pypi = bumped
    path = write(pypdf="9.9")  # not on the index
    before = path.read_bytes()
    with pytest.raises(OSError):
        assemble.refresh(path, pypi)
    assert path.read_bytes() == before
