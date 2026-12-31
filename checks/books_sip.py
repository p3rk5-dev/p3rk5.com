"""Checks what is The Books I Keep's and Time to Sip's own: what may be said of each, and the colours of their pages.
check.py, one folder up, runs this. Until 2026-12-30 each was a site of its own, and this was those sites' check.py."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Each app's name, as the subject of a mail from its pages says it (stonefold.mail_links).
NAMES = {"books": "The Books I Keep", "sip": "Time to Sip"}
FRAME, OWN = "pages/frame.css", {"books": "thebooksikeep/site.css", "sip": "timetosip/site.css", "": "pages/front.css"}
# What neither app's pages may say. (A price or the App Store: not until the app is out, and then on the owner's word.)
REFUSED = (r"[$€£]\s?\d", r"App Store", r"\bdownload\b", r"\bavailable now\b", r"TestFlight", r"In development",
           r"\bhealth", r"\bhydrat", r"end-to-end", r"\bfree\b", r"Dev Books", r"Bookshelf Dev", r"Double Tap")
REFUSED_OF = {"books": (r"Apple Watch", r"\bbarcode", r"\biPad\b"), "sip": ()}


def words_allowed(app, said):
    """"said" is the words of each page of the app's, by the page's name; for its address, only its own section's."""
    return [f"{name} says “{m.group(0)}”" for name, words in said.items() for pattern in REFUSED + REFUSED_OF[app]
            for m in re.finditer(pattern, words, re.I)]


def looks(name):
    """The colours of one stylesheet: Frost, and Tide twice (for a dark device, and for the theme key)."""
    text = (ROOT / name).read_text(encoding="utf-8")

    def block(selector):
        m = re.search(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", text)
        return dict(re.findall(r"(--[\w-]+|color-scheme):\s*([^;]+);", m.group(1))) if m else {}
    return block(":root"), block(":root:not([data-theme])"), block(':root[data-theme="tide"]')


def tide_matches():
    bad = []
    for name in (FRAME, *OWN.values()):
        frost, device, chosen = looks(name)
        bad += [f"{name} {role}: {device.get(role)} on a dark device, {chosen.get(role)} when chosen"
                for role in sorted({*device, *chosen}) if device.get(role) != chosen.get(role)]
        bad += [] if frost and device else [f"{name}: a block of colours is missing"]
    return bad


def colour(text):
    if text.startswith("#"):
        return [int(text[i:i + 2], 16) for i in (1, 3, 5)] + [1.0]
    return [float(n) for n in re.findall(r"[\d.]+", text)]


def over(top, under):
    return [t * top[3] + u * (1 - top[3]) for t, u in zip(top[:3], under)] + [1.0]


def contrast(a, b):
    def light(c):
        parts = [v / 255 for v in c[:3]]
        parts = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    low, high = sorted((light(a), light(b)))
    return (high + 0.05) / (low + 0.05)


def words_readable():
    """Every small word at 4.5 to 1 or more, in both looks, where the page is hardest to read on: under the glow, on a
    key. A key that is marked has the text colour on 14% of the accent."""
    bad = []
    for own in OWN.values():
        for look, at in (("Frost", 0), ("Tide", 2)):
            c = {role: colour(value) for name in (FRAME, own) for role, value in {**looks(name)[0], **looks(name)[at]}.items()
                 if value.startswith(("#", "rgb"))}
            page = over(c["--glow-b"], over(c["--glow-a"], c["--page"]))
            places = {"the page": c["--page"], "the page under its glow": page, "a key": over(c["--chip"], page)}
            pairs = [(role, place, c[role], ground) for role in ("--text", "--quiet", "--word") for place, ground in places.items()]
            pairs.append(("--text", "a marked key", c["--text"], over(c["--accent"][:3] + [0.14], page)))
            bad += [f"{own}, {look}: {role} on {place} is {contrast(a, b):.2f} to 1" for role, place, a, b in pairs if contrast(a, b) < 4.5]
    return bad
