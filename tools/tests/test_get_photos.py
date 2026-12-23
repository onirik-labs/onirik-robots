"""tools/get_photos.py copies the build photos from one commit of another repository. Here that repository is a folder made for the test."""
import subprocess
import sys

import pytest
from oniri_gen import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import get_photos  # noqa: E402


def commit(repo, files, message):
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    identity = ["-c", "user.name=test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", str(repo), *identity, "commit", "-q", "-m", message], check=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def photos(tmp_path):
    repo = tmp_path / "photos"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)
    first = commit(repo, {"build/a.jpg": "a1", "build/b.jpg": "b1", "README.md": "not a photo"}, "first")
    second = commit(repo, {"build/a.jpg": "a2", "build/c.jpg": "c2"}, "second")
    return repo, first, second


def test_the_photos_of_the_named_commit_come_and_not_newer_ones(photos, tmp_path):
    repo, first, second = photos
    out = tmp_path / "site/photos/build"
    assert get_photos.get(str(repo), first, out) == 2
    assert {file.name: file.read_text() for file in out.iterdir()} == {"a.jpg": "a1", "b.jpg": "b1"}  # not the README, not c.jpg


def test_a_photo_that_the_commit_does_not_have_stays(photos, tmp_path):
    repo, first, second = photos
    out = tmp_path / "build"
    out.mkdir()
    (out / "mine.jpg").write_text("not pushed yet")
    assert get_photos.get(str(repo), second, out) == 3
    assert {file.name: file.read_text() for file in out.iterdir()} == {"a.jpg": "a2", "b.jpg": "b1", "c.jpg": "c2", "mine.jpg": "not pushed yet"}


def test_a_commit_that_is_not_there_stops_it_with_what_git_said(photos, tmp_path):
    repo, first, second = photos
    with pytest.raises(SystemExit, match="git fetch failed"):
        get_photos.get(str(repo), "0" * 40, tmp_path / "build")
    assert not (tmp_path / "build").exists()


def test_the_second_run_gets_nothing(photos, tmp_path, monkeypatch, capsys):
    repo, first, second = photos
    out = tmp_path / "photos/build"
    monkeypatch.setattr(sys, "argv", ["get_photos.py", "--repo", str(repo), "--rev", first, "--out", str(out)])
    get_photos.main()
    assert (out.parent / "rev").read_text() == first + "\n" and "2 photos" in capsys.readouterr().out
    monkeypatch.setattr(get_photos, "get", lambda *args: pytest.fail("it asked the repository again"))
    get_photos.main()
    assert "already" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["get_photos.py", "--repo", str(repo), "--rev", second, "--out", str(out)])
    with pytest.raises(pytest.fail.Exception):  # another commit: it asks again
        get_photos.main()


def test_the_commit_in_the_program_is_a_whole_commit_name():
    assert len(get_photos.REV) == 40 and set(get_photos.REV) <= set("0123456789abcdef")
