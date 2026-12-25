"""Works out which fighter a caption really means.

Captions spell fighters by ear ("A Vloyev", "Brando Parachich"), so a plain text
search misses them. A heard name is only ever compared with the fighters on the
event's own card. Close calls come back as "check" and are never guessed.
"""
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Sequence, Tuple

SURE, CHECK = 0.78, 0.60       # at or above SURE = matched; between = ask
SECTION_HELP = 0.12            # extra when that fighter's bout is being talked about

# Spellings that sound the same. Order matters.
SOUNDS = [("tsch", "x"), ("cz", "x"), ("tch", "x"), ("sch", "x"), ("sh", "x"), ("ch", "x"),
          ("dge", "x"), ("dg", "x"), ("dz", "z"), ("ph", "f"), ("ck", "k"), ("th", "t"), ("wh", "w"),
          ("ie", "i"), ("ee", "i"), ("ea", "i"), ("ey", "i"), ("ay", "e"), ("oo", "u"), ("ou", "u"),
          ("w", "v"), ("q", "k"), ("c", "k"), ("y", "i"), ("j", "i"), ("z", "s"), ("d", "t")]


def plain(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"'s\b", "", s)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", s)).strip()


def sound(s: str) -> str:
    s = plain(s).replace(" ", "")
    for a, b in SOUNDS:
        s = s.replace(a, b)
    s = re.sub(r"h(?=[^aeiou]|$)", "", s)
    return re.sub(r"(.)\1+", r"\1", s)


def bones(s: str) -> str:
    """The consonants only: captions get vowels wrong far more often."""
    s = sound(s)
    return re.sub(r"[aeiou]", "", s)


def alike(a: str, b: str) -> float:
    sa, sb = sound(a), sound(b)
    if not sa or not sb:
        return 0.0
    whole = SequenceMatcher(None, sa, sb, autojunk=False).ratio()
    ba, bb = bones(a), bones(b)
    bone = SequenceMatcher(None, ba, bb, autojunk=False).ratio() if len(ba) > 1 and len(bb) > 1 else 0
    return max(whole, 0.5 * whole + 0.5 * bone)


@dataclass
class Match:
    heard: str
    fighter: Optional[str]     # the real name, or None
    score: float
    status: str                # "sure", "check" or "none"


def score(heard: str, fighter: str) -> float:
    h, f = plain(heard).split(), plain(fighter).split()
    if not h or not f:
        return 0.0
    if len(h) == 1 and len(h[0]) == len(f) and h[0] == "".join(w[0] for w in f):
        return 1.0                                   # CLD, MVP
    if len(f) == 1 and f[0] in h:
        return 1.0                                   # the card only has a surname
    joined, last = "".join(h), "".join(f[1:]) or f[0]
    best = alike(joined, "".join(f))                 # full name against full name
    best = max(best, alike(joined, last), 0.97 * alike(joined, f[-1]))   # surname only
    if len(h) >= 2:
        # First and last looked at apart, so Bruno Silva is not Danny Silva.
        for cut in range(1, len(h)):
            first, rest = alike("".join(h[:cut]), f[0]), alike("".join(h[cut:]), last)
            best = max(best, 0.4 * first + 0.6 * rest)
        firsts = max(alike("".join(h[:c]), f[0]) for c in range(1, len(h)))
        if len(h[0]) > 2 and firsts < 0.45 and alike(joined, last) < 0.72:
            best = min(best, 0.55)
    elif len(joined) > 3:
        best = max(best, 0.9 * alike(joined, f[0]))  # first name only
    return best


def match(heard: str, card: Sequence[str], section: Sequence[str] = (),
          learned: Optional[Dict[str, str]] = None, nicknames: Optional[Dict[str, str]] = None) -> Match:
    key = plain(heard)
    for book in (learned or {}, nicknames or {}):
        if key in book and book[key] in card:
            return Match(heard, book[key], 1.0, "sure")
    ranked: List[Tuple[float, str]] = sorted(
        ((score(heard, f) + (SECTION_HELP if f in section else 0), f) for f in card), reverse=True)
    if not ranked:
        return Match(heard, None, 0.0, "none")
    top, who = ranked[0]
    second = ranked[1][0] if len(ranked) > 1 else 0.0
    top = min(top, 1.0)
    if top >= SURE and top - second >= 0.06:
        return Match(heard, who, top, "sure")
    if top >= CHECK:
        return Match(heard, who, top, "check")
    return Match(heard, None, top, "none")
