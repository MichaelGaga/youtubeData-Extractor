"""Draws assets/icon.png and icon.ico: transcript lines dropping into a tray. Run: python tools/draw_icon.py"""
from pathlib import Path

from PIL import Image, ImageDraw

S, INK, RED, WHITE = 1024, "#101114", "#c4122f", "#ffffff"
out = Path(__file__).resolve().parents[1] / "assets"
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((32, 32, 992, 992), 210, fill=INK)
for y, w in ((210, 560), (320, 400)):                                   # what was said
    d.rounded_rectangle(((S - w) // 2, y, (S + w) // 2, y + 62), 31, fill=WHITE)
d.rounded_rectangle((452, 440, 572, 640), 20, fill=RED)                 # pulled down
d.polygon([(332, 600), (692, 600), (512, 780)], fill=RED)
d.line([(230, 700), (230, 850), (794, 850), (794, 700)], fill=WHITE, width=66, joint="curve")
for x in (230, 794):
    d.ellipse((x - 33, 667, x + 33, 733), fill=WHITE)
img.resize((256, 256), Image.LANCZOS).save(out / "icon.png")
img.save(out / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
