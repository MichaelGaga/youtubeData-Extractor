"""The weekly look for a newer YouTube reader. The real list isn't asked."""

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fresh_reader  # noqa: E402

NOW = dt.datetime(2026, 12, 26, tzinfo=dt.timezone.utc)


def out(day, yanked=False):
    return [{"upload_time_iso_8601": f"2026-12-{day:02d}T10:00:00.000000Z", "yanked": yanked}]


def test_picks_the_newest_that_has_settled():
    listed = {"2026.12.2": out(2), "2026.12.12": out(12), "2026.12.20": out(20, True), "2026.12.22.1.dev0": out(22), "2026.12.25": out(25), "2026.12.23": []}
    assert fresh_reader.newest(listed, NOW) == "2026.12.12"          # not pulled back, not a test version, out for two days


def test_moves_the_files_and_only_when_newer(tmp_path):
    (tmp_path / "extractor").mkdir()
    (tmp_path / "release-notes").mkdir()
    needs, code = tmp_path / "requirements.txt", tmp_path / "extractor" / "__init__.py"
    needs.write_text("requests>=2.32\nyt-dlp[default]==2026.9.30\ncertifi\n")
    code.write_text('APP_NAME = "x"\n__version__ = "1.3.9"\n')
    assert fresh_reader.move(tmp_path, "2026.12.12") == "1.3.10"
    assert "yt-dlp[default]==2026.12.12\n" in needs.read_text() and '"1.3.10"' in code.read_text()
    assert "yt-dlp 2026.12.12. It was 2026.9.30" in (tmp_path / "release-notes" / "1.3.10.md").read_text()
    for same_or_older in ("2026.12.12", "2026.9.30"):
        assert fresh_reader.move(tmp_path, same_or_older) == "" and '"1.3.10"' in code.read_text()


def test_the_real_files_are_the_shape_it_expects():
    assert fresh_reader.re.search(r"^yt-dlp\[default\]==[\d.]+$", (ROOT / "requirements.txt").read_text(encoding="utf-8"), fresh_reader.re.M)
