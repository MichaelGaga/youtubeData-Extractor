"""Uses the installed app like a person would, with real clicks and typing. Windows only; see full-run.yml.

python tools/full_run.py "path to YouTube Data Extractor.exe"
YouTube sometimes turns GitHub's PCs away. Then the transcript is a stand-in, and the last line says so.
"""

import base64
import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["EXTRACTOR_HOME"] = tempfile.mkdtemp()            # for this script only. The app uses the real folder

from PIL import ImageGrab  # noqa: E402
from pywinauto import Desktop, keyboard, mouse  # noqa: E402

from extractor import engine  # noqa: E402

CHANNEL = "https://www.youtube.com/@ufc"
PROMPT = "Name every fighter the video talks about, and say in one sentence what was said about each."
HOME = Path.home() / ".youtube-data-extractor"
desk = Desktop(backend="uia")


def picture(name: str) -> None:
    out = io.BytesIO()
    ImageGrab.grab().save(out, "PNG", optimize=True)
    text = base64.b64encode(out.getvalue()).decode()
    print(f"==PICTURE {name}.png==")
    for i in range(0, len(text), 3000):
        print("==B64 " + text[i:i + 3000])
    print("==END==", flush=True)


def step(what: str) -> None:
    print(f"OK  {what}", flush=True)


def wait(ready, what: str, seconds: float = 30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            got = ready()
            if got:
                return got
        except Exception:  # noqa: BLE001 - the window is still drawing
            pass
        time.sleep(0.5)
    raise AssertionError(f"waited {seconds:.0f} s for: {what}")


class App:
    def __init__(self, exe: str):
        env = {k: v for k, v in os.environ.items() if k != "EXTRACTOR_HOME"}
        self.run = subprocess.Popen([exe], env=env)  # noqa: S603
        self.win = desk.window(title="YouTube Data Extractor", process=self.run.pid, top_level_only=True)
        self.win.wait("visible", 60)
        time.sleep(3)

    def all(self, kind: str, name=None):
        return [w for w in self.win.descendants(control_type=kind) if w.is_visible() and (name is None or w.window_text() == name)]

    def press(self, name: str) -> None:
        wait(lambda: self.all("Button", name) + self.all("CheckBox", name), f"the {name} button")[0].click_input()
        time.sleep(0.6)

    def says(self, text: str) -> bool:
        return any(text in w.window_text() for w in self.win.descendants() if w.is_visible())

    def type_in(self, box, text: str) -> None:
        box.click_input()
        keyboard.send_keys("^a{DELETE}")
        keyboard.send_keys(text, with_spaces=True, with_newlines=True, pause=0.005)

    def pop_up(self, title: str):
        return wait(lambda: next((w for w in [*desk.windows(title=title), *self.win.descendants(title=title, control_type="Window")]), None),
                    f"the pop-up {title}")

    def answer(self, title: str, name: str) -> None:
        box = self.pop_up(title)
        next(b for b in box.descendants(control_type="Button") if b.window_text() == name).click_input()
        time.sleep(1)

    def close(self) -> None:
        self.win.close()
        self.run.wait(30)


def choose(videos: list) -> tuple:
    """A video near the top of the app's list, with its real transcript if YouTube hands it over."""
    top = sorted(videos, key=lambda v: v["about"], reverse=True)[:12]
    short = [v for v in top if 60 <= v["seconds"] <= 1200 and v["title"].isascii()]
    why = "no short video near the top"
    for v in short[:4]:
        try:
            got = engine.read_video(v)
            if got.lines:
                return v, f"real captions from YouTube ({sum(len(t.split()) for _, t in got.lines)} words)"
            why = f"\"{v['title']}\" has no captions"
        except Exception as ex:  # noqa: BLE001
            why = engine.clean(ex)
            print(f"{v['title']}: {why}")
    v = short[0]
    said = ["welcome back everyone today we look at the main event", "i really like alex pereira to win this one by knockout",
            "his left hook is the best in the division and he keeps his range", "the price is minus one fifty and i put two units on it",
            "magomed ankalaev is dangerous on the ground so i am a little worried", "if he gets takedowns early it changes the whole fight",
            "still my pick is pereira inside three rounds", "that is all for today good luck with your bets"]
    folder = HOME / "results" / "transcripts"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{v['id']}.json").write_text(json.dumps({
        "id": v["id"], "title": v["title"], "channel": "UFC", "day": v["about"], "seconds": v["seconds"], "live": False,
        "captions": "automatic", "lines": [[i * 6.0, t] for i, t in enumerate(said)]}), encoding="utf-8")
    return v, f"a stand-in transcript, because YouTube said: {why}"


def press_delete(app: App) -> None:
    """The first row's Delete button. Windows doesn't list buttons inside a table, so it's found by where it is."""
    row = wait(lambda: [w for w in app.win.descendants(control_type="DataItem") if w.window_text() == "qwen2.5:1.5b"], "the page in the list")[0]
    edge = app.all("Button", "Open the folder")[0].rectangle().right
    mouse.click(coords=(edge - 58, row.rectangle().mid_point().y))


def main(exe: str) -> None:
    assert not HOME.exists(), "not a clean PC"
    today = dt.date.today()
    video, source = choose(engine.list_videos(CHANNEL, today - dt.timedelta(14), today))
    print(f"Video: {video['title']} ({video['id']}). Transcript: {source}", flush=True)

    long_ago = engine.list_videos(CHANNEL, today - dt.timedelta(90), today)
    first = min(v["about"] for v in long_ago if v["about"])
    assert first <= (today - dt.timedelta(80)).isoformat(), f"90 days only went back to {first}: {len(long_ago)} videos"
    step(f"lists a busy channel's last 90 days whole ({len(long_ago)} videos, back to {first})")

    app = App(exe)
    wait(lambda: app.says("Paste a channel"), "the guide on the first open")
    step("opens, and the guide starts by itself")
    picture("1-first-open")
    app.press("Close guide")
    boxes = sorted(app.all("Edit"), key=lambda w: (w.rectangle().left, w.rectangle().top))
    links = boxes[0]
    app.type_in(links, CHANNEL)
    app.press("Last 14 days")
    app.press("Find videos")
    wait(lambda: app.says(" of ") and app.says("ticked"), "the videos", 120)
    step("finds the channel's videos on YouTube")
    wait(lambda: [w for w in app.win.descendants(control_type="DataItem") if w.window_text() == video["title"]], "the video in the list")[0].click_input()
    wait(lambda: app.says("1 of "), "the tick")
    step("ticks one")
    prompt = sorted((w for w in app.all("Edit") if w.rectangle().left > links.rectangle().right), key=lambda w: w.rectangle().top)[0]
    app.type_in(prompt, PROMPT)
    app.press("Find models")
    wait(lambda: "qwen2.5:1.5b" in (HOME / "config.json").read_text(encoding="utf-8"), "the model from Ollama")
    step("finds the model in Ollama")
    picture("2-ready")
    app.press("Read the ticked videos")
    pages = HOME / "results"
    page = wait(lambda: next(iter(pages.glob("Digest*.html")), None), "the finished page", 900)
    wait(lambda: app.all("Button", "Back"), "the page to open")
    text = page.read_text(encoding="utf-8")
    assert PROMPT in text and "qwen2.5:1.5b" in text and "The AI gave no answer" not in text, text[-3000:]
    step(f"a real AI answered, and the page opened by itself ({len(text):,} letters)")
    picture("3-finished-page")

    app.press("Pull videos")
    app.type_in(prompt, "Something else")
    app.press("Past prompts")
    app.pop_up("Past prompts")
    picture("4-past-prompts")
    app.answer("Past prompts", "Use this prompt")
    wait(lambda: PROMPT in prompt.window_text() or PROMPT in prompt.iface_value.CurrentValue, "the old prompt in the box")
    step("Past prompts brings the prompt back")

    combos = sorted((w for w in app.all("ComboBox") if w.rectangle().left > links.rectangle().right), key=lambda w: w.rectangle().top)
    combos[0].click_input()
    keyboard.send_keys("{END}{ENTER}")
    time.sleep(1)
    site = sorted((w for w in app.all("Edit") if w.rectangle().left > links.rectangle().right), key=lambda w: w.rectangle().top)[1]
    app.type_in(site, "localhost:11434")         # Ollama also answers the way online AIs do, so it can play the part
    app.press("Find models")
    time.sleep(3)
    app.type_in(combos[1], "qwen2.5:1.5b")
    keyboard.send_keys("{ENTER}")                # closes the list of matches
    picture("5-other-ai")
    app.press("Read the ticked videos")
    page = wait(lambda: next((f for f in pages.glob("Digest*.html") if f != page), None), "the second page", 900)
    wait(lambda: app.all("Button", "Back"), "the page to open")
    text = page.read_text(encoding="utf-8")
    assert "The AI gave no answer" not in text and "turned this one down" not in text, text[-3000:]
    assert json.loads((HOME / "config.json").read_text(encoding="utf-8"))["other_address"] == "localhost:11434"
    step("Other works too: any AI by its address")
    picture("6-second-page")

    app.press("Finished pages")
    if app.all("Button", "Back"):
        app.press("Back")
    press_delete(app)
    app.pop_up("Delete this page?")
    picture("7-delete-asks")
    keyboard.send_keys("{ENTER}")
    time.sleep(1)
    assert page.exists(), "Enter deleted it"
    step("Delete asks first, and Enter doesn't delete")
    press_delete(app)
    app.answer("Delete this page?", "Delete")
    wait(lambda: not page.exists(), "the page to go")
    import comtypes.client
    names = [i.Name for i in comtypes.client.CreateObject("Shell.Application", dynamic=True).NameSpace(10).Items()]
    assert any(page.stem in n for n in names), f"not in the Recycle Bin: {names}"
    step("Delete puts it in the Recycle Bin")

    app.close()
    saved = json.loads((HOME / "config.json").read_text(encoding="utf-8"))
    assert saved["links"] == CHANNEL and saved["prompt"] == PROMPT, saved
    app = App(exe)
    assert not app.says("Paste a channel")
    picture("8-opened-again")
    app.close()
    step("closes, and opens again with everything still there")
    print(f"FULL RUN OK, with {source}")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except BaseException:
        picture("failed")
        raise
