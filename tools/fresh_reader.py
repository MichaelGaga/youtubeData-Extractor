"""Moves the app to the newest YouTube reader (yt-dlp), ready to be tested and released. See fresh-reader.yml.

python tools/fresh_reader.py          Prints the new app version, or nothing when the reader is already the newest.
YouTube changes often, and an old reader then stops working. A reader has to be out for two days first, so a bad one can be pulled back.
"""

import datetime as dt
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = "https://pypi.org/pypi/yt-dlp/json"
SETTLE = dt.timedelta(days=2)


def parts(version: str) -> tuple:
    return tuple(int(x) for x in version.split("."))


def newest(releases: dict, now: dt.datetime) -> str:
    """The newest full release that has been out long enough and wasn't pulled back."""
    good = [v for v, files in releases.items() if re.fullmatch(r"[\d.]+", v) and files and not any(f["yanked"] for f in files)
            and now - dt.datetime.fromisoformat(files[0]["upload_time_iso_8601"].replace("Z", "+00:00")) >= SETTLE]
    return max(good, key=parts)


def move(root: Path, reader: str) -> str:
    """Writes the new reader and the next app version into the files. Empty when there is nothing to do."""
    needs, code = root / "requirements.txt", root / "extractor" / "__init__.py"
    listed, source = needs.read_text(encoding="utf-8"), code.read_text(encoding="utf-8")
    now = re.search(r"^yt-dlp\[default\]==([\d.]+)$", listed, re.M)[1]
    if parts(reader) <= parts(now):
        return ""
    old = re.search(r'__version__ = "([\d.]+)"', source)[1]
    *front, last = parts(old)
    new = ".".join(map(str, (*front, last + 1)))
    needs.write_text(listed.replace(f"=={now}", f"=={reader}"), encoding="utf-8")
    code.write_text(source.replace(f'"{old}"', f'"{new}"'), encoding="utf-8")
    notes = root / "release-notes" / f"{new}.md"
    if not notes.exists():
        notes.write_text(f"**A newer YouTube reader.**\n\n- The part that reads YouTube is now yt-dlp {reader}. It was {now}.\n", encoding="utf-8")
    return new


if __name__ == "__main__":
    with urllib.request.urlopen(LIST, timeout=30) as r:  # noqa: S310 - a fixed https address
        print(move(ROOT, newest(json.load(r)["releases"], dt.datetime.now(dt.timezone.utc))))
