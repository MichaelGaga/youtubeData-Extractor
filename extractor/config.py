"""What you typed last time, saved on this PC only."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import paths, secret
from .ai import Ai

FIRST_PROMPT = "Sum up this video in short points for someone who bets on fights."


@dataclass
class Settings:
    links: str = ""
    prompt: str = FIRST_PROMPT
    notes_too: bool = True
    address: str = "localhost"
    model: str = ""                                        # on Ollama
    other_address: str = ""                                # for "other"
    place: str = "ollama"                                  # which AI: see ai.PLACES
    keys: dict = field(default_factory=dict)               # locked API keys, by place
    online_models: dict = field(default_factory=dict)      # the model last used at each place
    guide_done: bool = False

    def ai(self, place: str) -> Ai:
        """What you last used there, ready to ask."""
        if place == "ollama":
            return Ai(place, self.model, address=self.address)
        return Ai(place, self.online_models.get(place, ""), self.other_address if place == "other" else "", key=secret.unlock(self.keys.get(place, "")))

    def remember(self, ai: Ai) -> None:
        if not ai.online:
            self.address, self.model = ai.address, ai.model
            return
        if ai.place == "other":
            self.other_address = ai.address
        self.online_models = {**self.online_models, ai.place: ai.model}
        self.keys = {k: v for k, v in self.keys.items() if k != ai.place}
        if ai.key:
            self.keys[ai.place] = secret.lock(ai.key)

    def save(self) -> None:
        paths.write(paths.config_path(), json.dumps(asdict(self), indent=1))


def _read(path: Path) -> Settings | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        known = {k: type(v) for k, v in asdict(Settings()).items()}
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
