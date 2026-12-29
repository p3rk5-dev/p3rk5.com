#!/usr/bin/env python3
"""Checks the site before it is published.

    python3 check.py              look at the files in this folder, and compare the Home of each app's own site,
                                  which is made from them, with them (this part needs the network)
    python3 check.py --live       also compare p3rk5.com with them (run it after publishing)
    python3 check.py --there DOCS compare with the Home in that site's folder instead of the published one (once
                                  for each folder; the CNAME in it says which site it is)
    python3 check.py --write-copy DOCS   make that Home again, in that site's folder (as many as are named)

Only --write-copy changes anything. It ends with an error if anything is wrong.
"""
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
SITE = "https://p3rk5.com/"
PAGE_FILES = ("index.html", "styles.css", "script.js", "early.js")
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; "
          "img-src 'self' data:; base-uri 'none'; form-action 'none'")

# An app's own site is this page too, with that app printed (see "Crossing" in script.js). Its Home is made from the
# files here, by site_there below, and from nothing else: both scripts letter for letter, and the page and the
# stylesheet with the changes listed there. Only the lines that say what the page is to a search engine or a link
# preview (its title, description, previews and own address) are that site's own, and are left as they are there.
# The three are the apps in SITES in script.js.
ICON_PNG = '<link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png">'
ICON_ICO = '<link rel="icon" href="/favicon.ico" sizes="32x32">'


class Site(NamedTuple):
    app: str               # the name of the app's section here
    icon: str              # that site's small icon
    policy: str            # what that site's pages may load: its own rule, stricter than the one here
    pages: str             # its pages that the section here links to
    old_copy: bool         # whether the page is in its /p3rk5/ folder once more, for links made before 2026-12-27
    own_pictures: bool     # whether the app's pictures are kept there, and copied from there to here


SITES = {
    "stonefoldapp.com": Site("stonefold", ICON_ICO, "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'", "guide|privacy|support", True, True),
    "thebooksikeep.com": Site("books", ICON_PNG, "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'", "privacy|support", False, False),
    "timetosip.com": Site("sip", ICON_PNG, "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'", "privacy|support", False, False),
}
PICTURES = "pictures/"   # here a folder for each app; on Stonefold's site its own stand in no folder, as they always have
HOME = "index.html"
COPY = "p3rk5/"          # where the stylesheet and scripts are on an app's site
OWN_LINES = re.compile(r'<title>.*?<link rel="canonical"[^>]*>', re.S)
HEAD = """  {own}
  <meta http-equiv="Content-Security-Policy" content="{policy}">
  <meta name="referrer" content="no-referrer">
  <meta name="color-scheme" content="dark light">
  <meta name="theme-color" content="#090b0f">
  {icon}
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="stylesheet" href="/p3rk5/styles.css">
  <script src="/p3rk5/early.js"></script>{look}
  <script src="/p3rk5/script.js" defer blocking="render"></script>
</head>"""
# Home remembers the look, as that site's other pages do. The script that does it is that site's own (look.js):
# nothing here keeps anything.
LOOK = '\n  <script src="/look.js"></script>'
OLD_OWN = """<title>Stonefold</title>
  <meta name="robots" content="noindex">
  <noscript><meta http-equiv="refresh" content="0; url=/"></noscript>"""

page, styles, script, early = ((HERE / name).read_text(encoding="utf-8") for name in PAGE_FILES)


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
    bad = []
    for name in ("early.js", "script.js"):
        try:
            run = subprocess.run(["node", "--check", str(HERE / name)], capture_output=True, text=True)
        except FileNotFoundError:
            return ["node is not installed, so the scripts were not checked"]
        bad += [] if run.returncode == 0 else [run.stderr.strip()]
    return bad


def in_scripts(pattern):
    return found(pattern, script, "script.js") + found(pattern, early, "early.js")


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
    bad += in_scripts(r"\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|import)\s*\(")
    return bad


def keeps_nothing():
    return in_scripts(r"document\.cookie|localStorage|sessionStorage|indexedDB")


def no_test_code():
    return in_scripts(r"console\.\w+|\bdebugger\b|DEBUG\S*|window\.__\w+")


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
    crossing = re.search(r"const SITES = new Map\(\[(.*?)\]\);", script, re.S)
    there = dict(re.findall(r"\['([\w-]*)', 'https://([\w.]+)'\]", crossing.group(1))) if crossing else {}
    if there != {"": "p3rk5.com", **{site.app: address for address, site in SITES.items()}}:
        bad.append(f"SITES in script.js and SITES in check.py are not the same: {there}")
    return bad if listed else ["PLACES was not found in script.js"]


def fetched(*addresses, several=False):
    """What curl got from an address, or None if it could not be read. With "several", a list of "-o", a file and an
    address for each, saved there."""
    command = ["curl", "-sf", "--max-time", "90"] + (["--parallel"] if several else [])
    got = subprocess.run(command + list(addresses), capture_output=True)
    return None if got.returncode else got.stdout


def pictures_there(address):
    """Every app's pictures, as a site holds them: its name for each, and the file here."""
    own = SITES[address].app if SITES[address].own_pictures else None
    return {(PICTURES + f.name if f.parent.name == own else str(f.relative_to(HERE))): f
            for f in sorted((HERE / PICTURES).glob("*/*.jpg"))}


def pictures_used():
    """The pictures kept here are the ones the page uses, no more and no fewer."""
    named = set(re.findall(re.escape(PICTURES) + r"[\w-]+/[\w.-]+", page))
    kept = {str(f.relative_to(HERE)) for f in (HERE / PICTURES).glob("**/*") if f.is_file() and f.name != ".DS_Store"}
    return [f"{name} is not here" for name in sorted(named - kept)] + \
           [f"{name} is here, but the page does not use it" for name in sorted(kept - named)]


def site_there(address, home):
    """The files an app's site serves that are made from the ones here, by name, as they should be.
    "home" is its Home as it is now, for the lines that are its own (OWN_LINES)."""
    site, own = SITES[address], OWN_LINES.search(home)
    if not own:
        return None
    p = re.sub(r"[ \t]*<!--.*?-->\n?", "", page, flags=re.S)          # those sites' pages carry no comments
    # There the page is the app's, so with scripts off its section comes first. For a search engine its headline is the
    # page's main heading, and the one in the first lines comes second. They look as they do here.
    p = re.sub(r'<h1 class="headline"(.*?)</h1>', r'<h2 class="headline"\1</h2>', p, flags=re.S)
    mine = re.search(rf'[ \t]*<section class="entry place wide" id="{site.app}" data-place>.*?</section>\n+', p, re.S).group(0)
    p = p.replace(mine, "")
    shelf = re.search(r'<div id="shelf">\n+', p)
    p = p[:shelf.end()] + re.sub(r"<h2>(.*?)</h2>", r"<h1>\1</h1>", mine, count=1) + p[shelf.end():]
    p = p.replace('<html lang="en">', f'<html lang="en" data-guest="{site.app}">', 1)            # the mark both scripts go by
    if site.own_pictures:
        p = p.replace(f"{PICTURES}{site.app}/", PICTURES)
    p = p.replace(PICTURES, "/" + PICTURES)                         # every site has all the pictures
    p = re.sub(rf'https://{re.escape(address)}/({site.pages})/" rel="noopener noreferrer"', r'/\1/"', p)     # and its own pages
    # Those sites don't name the owner, and Otto's links do. There they lead back here, to Otto.
    p = re.sub(r'href="https://github\.com/[^"]*" rel="noopener noreferrer"', 'href="#otto" data-cmd="otto"', p)
    p = p.replace(". Opens Otto's page on GitHub", "").replace('aria-label="Otto\'s page on GitHub"', 'aria-label="Otto"')
    # (A dot for each letter: a shorter line would wrap in another place, and all below it would jump.
    # Safari would break the line at a "/" beside a dot, never between a "/" and letters: \u2060 forbids that break.)
    p = re.sub(r"github\.com/([\w-]+)/", lambda m: "github.com/\u2060" + "•" * len(m[1]) + "/\u2060", p).replace("data-copy>", 'data-cmd="otto">')
    # A place opened in a new tab, or its address copied, leads to the real one: the address there is only "/".
    p = p.replace(f'href="#{site.app}" data-cmd', 'href="/" data-cmd')
    p = re.sub(r'href="(#[a-z]+)" data-cmd', r'href="https://p3rk5.com/\1" rel="noopener noreferrer" data-cmd', p)
    # Its own first lines, icons, content rule (stricter: no "data:") and addresses.
    start, end = p.index("  <title>"), p.index("</head>") + len("</head>")
    made = {HOME: p[:start] + HEAD.format(own=own.group(0), look=LOOK, icon=site.icon, policy=site.policy) + p[end:]}
    if site.old_copy:
        made[COPY + "index.html"] = p[:start] + HEAD.format(own=OLD_OWN, look="", icon=site.icon, policy=site.policy) + p[end:]
    # The name Stonefold is cut out by a drawing written into the stylesheet as a "data:" address, which those
    # sites' rule refuses. There the same drawing is a file.
    m = re.search(r'url\("data:image/svg\+xml,([^"]*)"\)', styles)
    made[COPY + "styles.css"] = styles[:m.start()] + 'url("/p3rk5/name.svg")' + styles[m.end():]
    made[COPY + "name.svg"] = unquote(m.group(1)) + "\n"
    return {**made, COPY + "script.js": script, COPY + "early.js": early}


def site_matches(address, folder=None):
    """An app's site serves this page as its Home, and all the pictures. Publish that site first, then this one."""
    where = folder or f"https://{address}/"
    pictures = pictures_there(address)
    with tempfile.TemporaryDirectory() as got:
        if folder:
            read = lambda name: (folder / name).read_bytes() if (folder / name).is_file() else None
        else:
            stamp = f"?check={hash(script + page) & 0xffffffff:x}"
            read = lambda name: fetched(f"https://{address}/{name.removesuffix('index.html')}{stamp}")
        home = read(HOME)
        made = site_there(address, home.decode("utf-8")) if home else None
        if made is None:
            return [f"Home could not be read from {where}, or its own first lines are not there"]
        bad = []
        for name, mine in made.items():
            found_there = home if name == HOME else read(name)
            if found_there is None:
                bad.append(f"{name} could not be read from {where}")
            elif found_there != mine.encode("utf-8"):
                bad.append(f"{name} on {where} is not what this page makes")
        if folder:
            held = {name: folder / name for name in pictures}
        else:
            held = {name: Path(got) / name.replace("/", "-") for name in pictures}
            fetched(*(part for name in pictures for part in ("-o", str(held[name]), f"https://{address}/{name}")), several=True)
        bad += [f"{name} on {where} is not the picture here" for name, mine in pictures.items()
                if not held[name].is_file() or held[name].read_bytes() != mine.read_bytes()]
    return bad + (["bring it up to date with --write-copy, and publish that site before this one"] if bad else [])


def write_there(address, folder):
    made = site_there(address, (folder / HOME).read_text(encoding="utf-8"))
    if made is None:
        print(f"{folder / HOME} has none of the lines that are that site's own (its title to its canonical link)")
        return False
    (folder / COPY).mkdir(exist_ok=True)
    for name, text in made.items():
        (folder / name).write_text(text, encoding="utf-8")
        print(f"wrote {folder / name}")
    own = SITES[address].app if SITES[address].own_pictures else None
    for name, mine in pictures_there(address).items():
        if mine.parent.name != own:             # its own pictures are kept there: they are never written from here
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(mine.read_bytes())
    print(f"wrote the pictures in {folder / PICTURES}")
    return True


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


def folders_named(option):
    """The folders named after an option, by the address in each one's CNAME."""
    words, named = sys.argv[1:], {}
    for i, word in enumerate(words):
        if word != option:
            continue
        for name in words[i + 1:]:
            if name.startswith("--"):
                break
            folder = Path(name)
            address = (folder / "CNAME").read_text(encoding="utf-8").strip() if (folder / "CNAME").is_file() else ""
            if address not in SITES:
                sys.exit(f"{folder} is not the folder of an app's site")
            named[address] = folder
    return named


def main():
    if "--write-copy" in sys.argv[1:]:
        named = folders_named("--write-copy")
        if not named:
            sys.exit("--write-copy needs the folder of an app's site")
        return 0 if all([write_there(address, folder) for address, folder in named.items()]) else 1
    there = folders_named("--there")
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
        ("Its pictures are the ones it uses", pictures_used()),
        *((f"{address}'s Home is this page", site_matches(address, there.get(address))) for address in SITES),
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
