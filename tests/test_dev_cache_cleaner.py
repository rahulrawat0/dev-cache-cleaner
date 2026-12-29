import json
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dev_cache_cleaner.cli import main
from dev_cache_cleaner.core import CacheEntry, delete_entries, human_size, scan


def make(path: Path, size: int = 100) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


@pytest.fixture()
def project(tmp_path):
    make(tmp_path / "app" / "node_modules" / "pkg" / "index.js", 5000)
    make(tmp_path / "app" / "__pycache__" / "app.pyc", 2000)
    make(tmp_path / "app" / "src" / "main.py", 300)
    make(tmp_path / "other" / ".next" / "build-manifest.json", 1000)
    return tmp_path


def test_scan_finds_caches_largest_first(project):
    entries = scan(project)
    names = [e.path.name for e in entries]
    assert names == ["node_modules", "__pycache__", ".next"]
    assert entries[0].size_bytes == 5000
    assert entries[0].category == "node"
    assert entries[1].regen_hint == "recreated when Python runs"


def test_scan_does_not_descend_into_found_cache(tmp_path):
    make(tmp_path / "node_modules" / "a" / "node_modules" / "b.js", 400)
    entries = scan(tmp_path)
    assert len(entries) == 1
    assert entries[0].size_bytes == 400


def test_target_needs_project_marker(tmp_path):
    make(tmp_path / "photos" / "target" / "pic.jpg", 100)
    make(tmp_path / "rust-app" / "Cargo.toml", 10)
    make(tmp_path / "rust-app" / "target" / "debug" / "app", 900)
    entries = scan(tmp_path)
    assert [str(e.path) for e in entries] == [str(tmp_path / "rust-app" / "target")]


def test_min_size_and_age_filters(project):
    assert [e.path.name for e in scan(project, min_bytes=3000)] == ["node_modules"]
    old = project / "app" / "__pycache__" / "app.pyc"
    past = time.time() - 40 * 86400
    os.utime(old, (past, past))
    os.utime(old.parent, (past, past))
    names = [e.path.name for e in scan(project, older_than_days=30)]
    assert names == ["__pycache__"]


def test_symlinks_never_followed_or_counted(tmp_path):
    outside = tmp_path / "outside"
    make(outside / "secret.txt", 9999)
    proj = tmp_path / "proj"
    make(proj / "node_modules" / "real.js", 100)
    os.symlink(outside, proj / "node_modules" / "linked")
    os.symlink(outside, proj / "__pycache__")
    entries = scan(proj)
    assert [e.path.name for e in entries] == ["node_modules"]
    assert entries[0].size_bytes == 100


def test_delete_only_known_caches_inside_root(project):
    entries = scan(project)
    deleted = delete_entries(entries, project)
    assert len(deleted) == 3
    assert not (project / "app" / "node_modules").exists()
    assert (project / "app" / "src" / "main.py").exists()

    fake = CacheEntry(
        path=project / "app" / "src", category="x", regen_hint="x",
        size_bytes=1, file_count=1, modified_at=time.time(),
    )
    with pytest.raises(ValueError):
        delete_entries([fake], project)
    assert (project / "app" / "src" / "main.py").exists()


def test_delete_refuses_outside_root(tmp_path):
    make(tmp_path / "elsewhere" / "node_modules" / "a.js", 10)
    entry = scan(tmp_path / "elsewhere")[0]
    with pytest.raises(ValueError):
        delete_entries([entry], tmp_path / "somewhere-else")


def test_scan_rejects_bad_path(tmp_path):
    with pytest.raises(ValueError):
        scan(tmp_path / "nope")


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(2048) == "2.0 KB"
    assert human_size(5 * 1024 * 1024) == "5.0 MB"


def test_cli_dry_run_deletes_nothing(project, capsys):
    assert main([str(project)]) == 0
    out = capsys.readouterr().out
    assert "Dry run only" in out
    assert (project / "app" / "node_modules").exists()


def test_cli_json_and_delete_with_yes(project, capsys):
    assert main(["--json", str(project)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total_bytes"] == 8000
    assert len(data["caches"]) == 3
    assert data["deleted"] is False

    assert main(["--delete", "--yes", str(project)]) == 0
    assert not (project / "app" / "node_modules").exists()
    assert (project / "app" / "src" / "main.py").exists()


def test_cli_bad_path_exit_code(tmp_path, capsys):
    assert main([str(tmp_path / "missing")]) == 2
