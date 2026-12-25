"""Lays a finished page out in blocks: what went in (videos, your prompt) in light boxes, what the AI wrote under black bars.

Works on the saved page, so pages made by older versions get it too. Qt draws boxes only as tables, hence the tables.
"""

import re

from .theme import INK

SHADE, STRIP = "#f4f4f2", "#e6e8ec"
GAP = "<p class=gap>&nbsp;</p>"
THIN = "<p class=thin></p>"                          # Qt puts a line above a table in a cell; this makes it a thin one
NAME, NAME_END = "<name>", "</name>"         # box() gives these a row of their own


def box(inside: str, title: str = "", bar: str = "", fill: str = "#ffffff") -> str:
    """A bordered box. bar is a black strip on top of it, title a plain heading inside it."""
    top = f"<tr><td class=bar bgcolor={INK}>{bar}</td></tr>" if bar else ""
    heading = f"<p class=what>{title}</p>" if title else ""
    start, end = f"<tr><td class=in bgcolor={fill}>", "</td></tr>"
    rows = f"{start}{heading}{inside}{end}".replace(NAME, f"{end}<tr><td class=name bgcolor={STRIP}>").replace(NAME_END, end + start)
    return (f"<table class=box width=100% cellspacing=0 cellpadding=0>{top}"
            f"{rows.replace(start + end, '')}</table>{GAP}")


def bar(what: str, title: str) -> str:
    return f"<span class=over>{what}</span><br><span class=big>{title}</span>"


def headings(answer: str) -> str:
    """Fighters' names become grey strips. The labels under them ("What was said:") stay small."""
    alone = re.compile(r"<h4>(.*?)</h4>|<p><strong>([^<]*)</strong></p>")
    has_names = any(m[1] and not plain(m[1]).endswith(":") for m in alone.finditer(answer))

    def swap(m) -> str:
        text = plain(m[1] or m[2])
        if text.endswith(":") or (m[2] and has_names):
            return f"<p class=label>{text.rstrip(':')}</p>"
        return NAME + text + NAME_END
    return re.sub(r"<p><strong>([^<]*):</strong>\s*(?=\S)(?!</p>)", r"<p class=label>\1</p><p>", alone.sub(swap, answer))


def plain(text: str) -> str:
    return re.sub(r"</?strong>", "", text).strip()


def fights(rest: str, event: str) -> str:
    rest = rest.replace(f"<h3>{event}</h3>", "")           # the bar above already says it
    rest = re.sub(r"<h3>(.*?)</h3>", r"<h4>\1</h4>", rest)
    rest = rest.replace("<div class=f>", "")
    return headings(rest).replace("<div class=n>", "<div class=n><hr>").replace("<div class=c><b>", "<div class=c><b class=chan>")


def lay_out(page: str, wide: bool = False) -> str:
    """The whole page in blocks: in a wide window the AI's answer on the left and everything else beside it.
    A transcript has no sections, so it is left as it is."""
    m = re.search(r"<main>(.*)</main>", page, flags=re.S)
    if not m or "<h2>" not in m[1]:
        return page
    head, *parts = re.split(r"(?=<h2>)", m[1])
    dates = re.search(r"<small>(.*?)</small>", head)
    model = re.search(r"<span class=k>(.*?)</span>", head)
    out = [f"{GAP}<p class=dates>Videos posted {dates[1] if dates else ''}"
           + (f"&nbsp;&nbsp; <span class=k>{model[1]}</span>" if model else "") + "</p>"]
    about, answered, sorted_notes = [], [], []
    for part in parts:
        title, rest = re.match(r"<h2>(.*?)</h2>(.*)", part, flags=re.S).groups()
        if title == "Videos":
            rest = re.sub(r"<div class=n><strong>(.*?)</strong><br>", r"<div class=n><span class=big>\1</span><br>", rest)
            first, *more = rest.split("<div class=n>")
            about.append(box(first + "<div class=n>" + "<div class=n><hr>".join(more), "Video" if len(more) < 2 else "Videos"))
        elif title == "Your prompt":
            asked, *answers = re.split(r"(?=<div class=f>)", rest)
            asked = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", asked)
            about.append(box(asked, title, fill=SHADE))
            for a in answers:
                video, said = re.match(r"<div class=f><h3>(.*?)</h3>(.*)", a, flags=re.S).groups()
                answered.append(box(headings(said.removesuffix("</div>")), bar=bar("The AI's answer", video)))
        else:
            event, _, day = title.partition(" <small>")
            sorted_notes.append(box(fights(rest, event), bar=bar("Sorted by fight" + (f", {day[:-8]}" if day else ""), event)))
    left, right = (answered, about + sorted_notes) if answered else (sorted_notes, about)
    if wide and left:
        out.append(f"<table width=100% cellspacing=0 cellpadding=0><tr><td width=60% valign=top>{THIN}{''.join(left)}</td>"
                   f"<td class=beside width=40% valign=top>{THIN}{''.join(right)}</td></tr></table>")
    else:
        out += about + answered + sorted_notes
    return page.replace(m[1], "".join(out))
