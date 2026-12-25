"""What you typed last time, saved on this PC only."""

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from . import paths

FIRST_PROMPT = "Sum up this video in short points for someone who bets on fights."


@dataclass
class Settings:
    links: str = ""
    prompt: str = FIRST_PROMPT
    notes_too: bool = True
    address: str = "localhost"
    model: str = ""
    guide_done: bool = False

    def save(self) -> None:
        paths.config_path().write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")


def _read(path: Path) -> Settings | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        known = {f.name: type(f.default) for f in fields(Settings)}
        return Settings(**{k: v for k, v in raw.items() if k in known and isinstance(v, known[k])})
    except (OSError, ValueError, AttributeError):
        return None


def load() -> Settings:
    """Your settings. The very first time, picks up what you typed in the test version."""
    saved = _read(paths.config_path())
    if saved:
        return saved
    home = Path.home()
    old = [f for d in (home / "Desktop", home / "OneDrive" / "Desktop", home / "Downloads")
           for pattern in ("Fight*Digest*/settings.json", "Fight*Digest*/Fight*Digest*/settings.json")
           for f in d.glob(pattern)]
    for f in sorted(old, key=lambda f: f.stat().st_mtime, reverse=True):
        found = _read(f)
        if found:
            return found
    return Settings()
