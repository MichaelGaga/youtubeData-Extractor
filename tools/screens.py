"""Takes a picture of every screen with made-up videos. Run: python tools/screens.py FOLDER [--print]

--print also writes the pictures into the log as text, for when there is nowhere to upload them.
"""

import base64
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["EXTRACTOR_HOME"] = tempfile.mkdtemp(prefix="extractor-screens-")

from PySide6.QtWidgets import QApplication  # noqa: E402

from extractor import config, engine, updater  # noqa: E402
from extractor.ui import theme  # noqa: E402
from extractor.ui.main_window import MainWindow  # noqa: E402

TITLES = [("Card preview: every fight, picks and prices", 2712, False), ("Weigh-in reaction and late line moves", 1130, False),
          ("LIVE fight night watch-along with bets", 14220, True), ("Main event breakdown: who has the better gas tank?", 905, False),
          ("Three underdogs I like this weekend", 688, False), ("Full card recap, what I got wrong and why", 3015, False),
          ("Live Q&A: bankroll, parlays and your questions about the next card", 7260, True)]


def main(out: Path, to_log: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    theme.apply(app)
    config.Settings(links="https://www.youtube.com/@examplefights\nhttps://www.youtube.com/@anothershow",
                    model="your-model:20b", guide_done=True).save()
    win = MainWindow()

    def shot(name: str, size=(1536, 793)) -> None:
        win.resize(*size)
        app.processEvents()
        win.guide.refresh()
        app.processEvents()
        win.grab().save(str(out / f"{name}.png"))

    win.show()
    app.processEvents()
    win.pull.links.clear()
    win.guide.start()
    shot("1-first-open")
    win.guide.finish()
    win.pull.links.setPlainText(win.settings.links or "https://www.youtube.com/@examplefights")
    today = dt.date.today()
    win.pull.fill({str(i): {"id": str(i), "title": t, "seconds": s, "live": live, "on": i in (0, 2, 3),
                            "about": str(today - dt.timedelta(days=i * 2))} for i, (t, s, live) in enumerate(TITLES)})
    for line in ("Looking through https://www.youtube.com/@examplefights", "  7 videos found."):
        win.pull.say(line)
    shot("2-videos-found")
    win.guide.start()
    shot("3-guide")
    win.guide.finish()
    win.pull.place.setCurrentIndex(win.pull.place.findData("gemini"))
    win.pull.address.setText("a-made-up-key-for-the-picture")
    win.pull.model.addItem("the-model-you-pick")
    win.pull.set_busy(True)
    win.pull.say("[1/3] Card preview: every fight, picks and prices")
    win.pull.say("  automatic captions, 8,214 words")
    shot("4-reading", (1366, 700))
    win.pull.set_busy(False)
    for i in range(3):
        video = engine.Video(str(i), TITLES[i][0], "Example fights", today, 60, False, "automatic", [(0.0, "hello")])
        page = engine.write_page([video], [], {}, today, today, {}, config.FIRST_PROMPT, {}, False, "gpt-oss:20b")
        page = page.rename(page.with_name(f"Digest {i}.html"))
        engine.remember(page, [video], config.FIRST_PROMPT, ("", "gemma3:12b", "gpt-oss:20b")[i])
    win.results.reload()
    win.show_page(1)
    win.update_bar.on_checked(updater.Release("9.0.0", "", 0, "", updater.PAGE), True)
    shot("5-finished-pages-and-update")
    win.close()
    if to_log:
        for f in sorted(out.glob("*.png")):
            print(f"PICTURE {f.name} " + base64.b64encode(f.read_bytes()).decode())


if __name__ == "__main__":
    main(Path(next((a for a in sys.argv[1:] if not a.startswith("--")), "screens")), "--print" in sys.argv)
