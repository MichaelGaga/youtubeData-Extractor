"""Where the app keeps its files. Installing, updating or uninstalling never touches them."""

import os
import sys
from pathlib import Path


def data_dir() -> Path:
    """Settings, saved transcripts and finished pages, all in one folder in your home folder."""
    override = os.environ.get("EXTRACTOR_HOME")
    base = Path(override) if override else Path.home() / ".youtube-data-extractor"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_path() -> Path:
    return data_dir() / "config.json"


def results_dir() -> Path:
    p = data_dir() / "results"
    p.mkdir(parents=True, exist_ok=True)
    return p


def write(path: Path, text: str) -> None:
    """Saves in one step, so a crash or power cut halfway never leaves a broken file."""
    half = path.with_name(path.name + ".new")
    half.write_text(text, encoding="utf-8")
    try:
        os.replace(half, path)
    except PermissionError:                      # another program has the old one open
        path.write_text(text, encoding="utf-8")
        half.unlink(missing_ok=True)


def base_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))


def resource(name: str) -> Path:
    """A file shipped with the app (works from source and from the exe)."""
    return base_dir() / "assets" / name


def deno() -> Path:
    """The small program YouTube's pages need to be read. It ships inside the app."""
    return base_dir() / "deno" / ("deno.exe" if sys.platform == "win32" else "deno")
