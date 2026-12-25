import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from extractor import updater


def answer(name="YouTube Data Extractor 9.10.0 - built 24-Dec-2026", digest=""):
    files = ["YouTube-Data-Extractor-Setup.exe", "Other.zip", "Something-Else.exe"]
    return {"name": name, "assets": [{"name": "YouTube-Data-Extractor-Setup.exe", "size": 3, "browser_download_url": "https://evil.example/x.exe"}] + [
        {"name": f, "size": 3, "digest": digest, "browser_download_url": updater.DOWNLOADS + "x/" + f} for f in files]}


def test_versions():
    assert updater.is_newer("2.10.0", "2.9.1")
    assert not updater.is_newer("2.9.1", "2.9.1")
    assert not updater.is_newer("", "2.9.1")


def test_picks_the_right_download_and_only_from_github():
    rel = updater.read_release(answer(), installed=True)
    assert rel.version == "9.10.0" and rel.url == updater.DOWNLOADS + "x/YouTube-Data-Extractor-Setup.exe"
    assert updater.read_release(answer(), installed=False).url == rel.url
    assert updater.read_release(answer("no version"), installed=True) is None


def test_download_checks_the_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "_open", lambda url, timeout: io.BytesIO(b"abc"))
    good = updater.read_release(answer(digest="sha256:" + hashlib.sha256(b"abc").hexdigest()), installed=True)
    assert updater.download(good, tmp_path / "a").read_bytes() == b"abc"
    bad = updater.read_release(answer(digest="sha256:" + "0" * 64), installed=True)
    with pytest.raises(OSError):
        updater.download(bad, tmp_path / "b")
    assert not (tmp_path / "b").exists()


def test_scripts_wait_install_and_reopen():
    s = updater.installer_script(Path("C:/t/setup.exe"), Path("C:/Users/100% me/App"), 1234)
    assert "PID eq 1234" in s and "/VERYSILENT" in s and "/CURRENTUSER" in s and "100%% me" in s and "YouTube Data Extractor.exe" in s


def test_no_internet_or_an_odd_answer_is_not_an_error(monkeypatch):
    monkeypatch.setattr(updater, "_open", lambda *_: io.BytesIO(json.dumps(answer()).encode()))
    assert updater.check().version == "9.10.0"
    monkeypatch.setattr(updater, "_open", lambda *_: io.BytesIO(b"<html>"))
    assert updater.check() is None

    def offline(*_):
        raise OSError
    monkeypatch.setattr(updater, "_open", offline)
    assert updater.check() is None


@pytest.fixture
def folders(tmp_path, monkeypatch):
    """This copy is in one folder, and the update is put together in another."""
    here, work = tmp_path / "app", tmp_path / "work"
    here.mkdir()
    monkeypatch.setattr(updater, "app_dir", lambda: here)
    monkeypatch.setattr(updater.tempfile, "mkdtemp", lambda prefix: work.mkdir() or str(work))
    return here, work


def test_an_installed_copy_gets_the_installer(folders, monkeypatch):
    here, work = folders
    (here / "unins000.exe").touch()
    monkeypatch.setattr(updater, "_open", lambda *_: io.BytesIO(b"abc"))
    seen = []
    script = updater.prepare(updater.read_release(answer()), seen.append)
    text = script.read_text(encoding="utf-8")
    assert (work / "setup.exe").read_bytes() == b"abc" and f'/DIR="{here}"' in text and seen[-1] == 100


def test_half_a_download_leaves_nothing_behind(folders, monkeypatch):
    here, work = folders
    (here / "unins000.exe").touch()
    monkeypatch.setattr(updater, "_open", lambda *_: io.BytesIO(b"ab"))
    with pytest.raises(OSError, match="didn't arrive whole"):
        updater.prepare(updater.read_release(answer()))
    assert not work.exists()


def test_an_unzipped_copy_gets_the_zip(folders, monkeypatch):
    here, work = folders
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr(f"x/{updater.EXE}", "new")
        z.writestr("x/_internal/a.dll", "new")
    monkeypatch.setattr(updater, "_open", lambda *_: io.BytesIO(data.getvalue()))
    text = updater.prepare(updater.Release("9.0.0", "x", 0)).read_text(encoding="utf-8")
    assert (work / "app" / updater.EXE).exists() and "robocopy" in text and str(here) in text
