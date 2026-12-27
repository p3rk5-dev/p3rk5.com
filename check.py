#!/usr/bin/env python3
"""Checks the site before it is published.

    python3 check.py              look at the files in this folder, and compare Stonefold's section
                                  with stonefoldapp.com's Home (this part needs the network)
    python3 check.py --live       also compare p3rk5.com with them (run it after publishing)
    python3 check.py --stonefold  print Stonefold's section as stonefoldapp.com's Home has it now,
                                  ready to set down in index.html

It changes nothing. It ends with an error if anything is wrong.
"""
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://p3rk5.com/"
PAGE_FILES = ("index.html", "styles.css", "script.js")
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; "
          "img-src 'self' data:; base-uri 'none'; form-action 'none'")

# Stonefold's section here is the Home of the app's own site, set down letter for letter. These are the
# only changes made on the way, each for a reason. Anything else that differs is a mistake.
STONEFOLD = "https://stonefoldapp.com/"
STONEFOLD_PICTURES = "pictures/stonefold/"
STONEFOLD_SWAPS = (
    ("<h1>", "<h2>"), ("</h1>", "</h2>"),                  # this page has a first heading of its own
    ('<div class="copy">', '<div class="words">'),         # here "copy" is the copy button
    ("/pictures/", STONEFOLD_PICTURES),                    # the pictures are copies kept in this folder
    ('href="/guide/"', f'href="{STONEFOLD}guide/" rel="noopener noreferrer"'),   # the guide stays on its own site
)

page, styles, script = ((HERE / name).read_text(encoding="utf-8") for name in PAGE_FILES)


class Page(HTMLParser):
    """Collects what the checks below ask about."""

    def __init__(self):
        super().__init__()
        self.ids, self.places, self.commands = [], [], set()
        self.loads, self.inline, self.policy = [], [], None

    def handle_starttag(self, tag, pairs):
        a = dict(pairs)
        line = self.getpos()[0]
        if a.get("id"):
            self.ids.append(a["id"])
        if "data-place" in a:
            self.places.append(a.get("id"))
        if a.get("data-cmd"):
            self.commands.add(a["data-cmd"])
        if a.get("http-equiv", "").lower() == "content-security-policy":
            self.policy = a.get("content")
        if tag == "style" or (tag == "script" and not a.get("src")):
            self.inline.append(f"line {line}: <{tag}> written into the page")
        self.inline += [f"line {line}: {name}=\"…\" on <{tag}>" for name in a
                        if name == "style" or name.startswith("on")]
        # A link a visitor follows may go anywhere. A file the page loads by itself may not.
        if tag == "link" and a.get("rel") != "canonical":
            self.loads.append((line, a.get("href")))
        self.loads += [(line, a[name]) for name in ("src", "poster") if a.get(name)]
        # A srcset names several files, each followed by its width.
        self.loads += [(line, part.split()[0]) for part in a.get("srcset", "").split(",") if part.strip()]


def found(pattern, text, name):
    return [f"{name} line {text.count(chr(10), 0, m.start()) + 1}: {m.group(0).strip()}"
            for m in re.finditer(pattern, text)]


def script_runs():
    try:
        run = subprocess.run(["node", "--check", str(HERE / "script.js")], capture_output=True, text=True)
    except FileNotFoundError:
        return ["node is not installed, so script.js was not checked"]
    return [] if run.returncode == 0 else [run.stderr.strip()]


def policy_kept(p):
    """The page's own rule about what it may load, and nothing in the page that the rule would block."""
    return ([] if p.policy == POLICY else [f"the Content-Security-Policy changed: {p.policy}"]) + p.inline


def own_files_only(p):
    bad = []
    for line, address in p.loads:
        if re.match(r"(https?:)?//", address or ""):
            bad.append(f"index.html line {line} loads {address}")
        elif address and not address.startswith("data:") and not (HERE / address).is_file():
            bad.append(f"index.html line {line} loads {address}, which is not here")
    bad += found(r"@import[^;]*|url\(\s*['\"]?(?:https?:)?//[^)]*\)", styles, "styles.css")
    bad += found(r"\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|import)\s*\(", script, "script.js")
    return bad


def keeps_nothing():
    return found(r"document\.cookie|localStorage|sessionStorage|indexedDB", script, "script.js")


def no_test_code():
    return found(r"console\.\w+|\bdebugger\b|DEBUG\S*|window\.__\w+", script, "script.js")


def light_colours_match():
    """The light colours are written twice: once for a light system, once for the theme command."""
    def block(selector):
        m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", styles)
        return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))) if m else {}
    system, chosen = block(":root:not([data-theme])"), block(':root[data-theme="light"]')
    if not system or not chosen:
        return ["one of the two light blocks in styles.css is missing"]
    return [f"{name}: {system.get(name, 'missing')} for a light system, {chosen.get(name, 'missing')} when chosen"
            for name in sorted({*system, *chosen}) if system.get(name) != chosen.get(name)]


def places_match(p):
    """A place needs a section, something to tap, and a line in PLACES."""
    m = re.search(r"const PLACES = \[(.*?)\n\s*\];", script, re.S)
    listed = re.findall(r"\[\s*'([\w-]+)'", m.group(1)) if m else []
    bad = [f"{name} is in PLACES but has no section in index.html" for name in listed if name not in p.places]
    bad += [f"{name} has a section but is not in PLACES in script.js" for name in p.places if name not in listed]
    bad += [f"{name} has nothing to tap" for name in p.places if name not in p.commands]
    bad += [f"id \"{name}\" is used twice" for name in sorted({i for i in p.ids if p.ids.count(i) > 1})]
    return bad if listed else ["PLACES was not found in script.js"]


def fetched(*addresses, into=None):
    """What curl got from each address, or None if any could not be read. With "into", saved there instead."""
    command = ["curl", "-sf", "--max-time", "90"]
    if into:
        command += ["--parallel", "--remote-name-all", "--output-dir", str(into)]
    got = subprocess.run(command + list(addresses), capture_output=True)
    return None if got.returncode else got.stdout


def lines_of(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def stonefold_there():
    """Home on stonefoldapp.com as it is now, with the few changes it gets here. None if it could not be read."""
    home = fetched(f"{STONEFOLD}?check={len(page):x}")
    if home is None:
        return None
    m = re.search(r'<section class="wrap hero twin">\n(.*?)\n</section>', home.decode("utf-8"), re.S)
    text = m.group(1) if m else ""
    for old, new in STONEFOLD_SWAPS:
        text = text.replace(old, new)
    return lines_of(text)


def stonefold_matches():
    """Stonefold's section is its own site's Home: the same words, the same pictures, the same files."""
    m = re.search(r'<div class="sf">\n(.*?)\n\s*</div>\s*</section>', page, re.S)
    if not m:
        return ['Stonefold\'s section was not found in index.html (<div class="sf">)']
    here, there = lines_of(m.group(1)), stonefold_there()
    if there is None:
        return [f"{STONEFOLD} could not be read, so Stonefold's section was not compared with it"]
    if not there:
        return [f"Home on {STONEFOLD} is no longer laid out as this check expects: read it and bring the check up to date"]
    bad = []
    if here != there:
        at = next((i for i, (a, b) in enumerate(zip(here, there)) if a != b), min(len(here), len(there)))
        bad += [f"the words differ from {STONEFOLD}, first at line {at + 1} of the section "
                "(python3 check.py --stonefold prints it as it should be)",
                "  here:  " + (here[at][:150] if at < len(here) else "nothing more"),
                "  there: " + (there[at][:150] if at < len(there) else "nothing more")]
    folder = HERE / STONEFOLD_PICTURES
    named = sorted(set(re.findall(re.escape(STONEFOLD_PICTURES) + r"([\w.-]+)", "\n".join(there))))
    kept = sorted(f.name for f in folder.glob("*") if f.is_file() and f.name != ".DS_Store")
    bad += [f"{STONEFOLD_PICTURES}{name} is not here" for name in named if name not in kept]
    bad += [f"{STONEFOLD_PICTURES}{name} is here, but Home on {STONEFOLD} does not use it" for name in kept if name not in named]
    with tempfile.TemporaryDirectory() as there_dir:
        if fetched(*(f"{STONEFOLD}pictures/{name}" for name in named), into=there_dir) is None:
            return bad + [f"the pictures on {STONEFOLD} could not all be read, so they were not compared"]
        bad += [f"{STONEFOLD_PICTURES}{name} is not the picture on {STONEFOLD}" for name in named
                if name in kept and (folder / name).read_bytes() != (Path(there_dir) / name).read_bytes()]
    return bad


def live_matches():
    bad = []
    for name in PAGE_FILES:
        mine = (HERE / name).read_bytes()
        # The made-up ending gets past any saved copy on the way.
        address = f"{SITE}{name}?check={hash(mine) & 0xffffffff:x}"
        got = subprocess.run(["curl", "-sf", "--max-time", "20", address], capture_output=True)
        if got.returncode:
            bad.append(f"{name} could not be read from {SITE}")
        elif got.stdout != mine:
            bad.append(f"{name} on {SITE} is not the one in this folder")
    return bad


def main():
    if "--stonefold" in sys.argv[1:]:
        there = stonefold_there()
        print("\n".join(there) if there else f"{STONEFOLD} could not be read")
        return 0 if there else 1
    p = Page()
    p.feed(page)
    checks = [
        ("The script has no errors", script_runs()),
        ("The page's privacy rule is whole", policy_kept(p)),
        ("It loads only its own files", own_files_only(p)),
        ("It keeps nothing in the browser", keeps_nothing()),
        ("No test code is left in", no_test_code()),
        ("The two light colour blocks match", light_colours_match()),
        ("Every place is wired up", places_match(p)),
        ("Stonefold's section is stonefoldapp.com's Home", stonefold_matches()),
    ]
    if "--live" in sys.argv[1:]:
        checks.append(("The live site is this folder", live_matches()))
    for label, problems in checks:
        print(("ok    " if not problems else "WRONG ") + label)
        for problem in problems:
            print("        " + problem)
    return 1 if any(problems for _, problems in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
