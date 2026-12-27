#!/usr/bin/env python3
"""Checks the site before it is published.

    python3 check.py              look at the files in this folder, and compare stonefoldapp.com's Home,
                                  which is made from them, with them (this part needs the network)
    python3 check.py --live       also compare p3rk5.com with them (run it after publishing)
    python3 check.py --there DOCS compare with the Home in that site's docs folder instead of the published one
    python3 check.py --write-copy DOCS   make that Home again, in that site's docs folder

Only --write-copy changes anything. It ends with an error if anything is wrong.
"""
import hashlib
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
SITE = "https://p3rk5.com/"
PAGE_FILES = ("index.html", "styles.css", "script.js", "early.js")
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; "
          "img-src 'self' data:; base-uri 'none'; form-action 'none'")

# Stonefold's own site is this page too, opened at Stonefold (see "Crossing" in script.js). Its Home is made from the
# files here, by site_there below, and from nothing else: both scripts letter for letter, and the page and the
# stylesheet with the changes listed there. Only the lines that say what the page is to a search engine or a link
# preview (its title, description, previews and own address) are that site's own, and are left as they are there.
STONEFOLD = "https://stonefoldapp.com/"
STONEFOLD_PICTURES = "pictures/stonefold/"
HOME = "index.html"
COPY = "p3rk5/"          # where its stylesheet and scripts are, and the same page again for links made before 2026-12-27
OWN_LINES = re.compile(r'<title>.*?<link rel="canonical"[^>]*>', re.S)
HEAD = """  {own}
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'">
  <meta name="referrer" content="no-referrer">
  <meta name="color-scheme" content="dark light">
  <meta name="theme-color" content="#090b0f">
  <link rel="icon" href="/favicon.ico" sizes="32x32">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="stylesheet" href="/p3rk5/styles.css">
  <script src="/p3rk5/early.js"></script>{look}
  <script src="/p3rk5/script.js" defer blocking="render"></script>
</head>"""
# Home remembers the look, as that site's other pages do. The script that does it is that site's own (docs/look.js):
# nothing here keeps anything.
LOOK = '\n  <script src="/look.js"></script>'
OLD_OWN = """<title>Stonefold</title>
  <meta name="robots" content="noindex">
  <noscript><meta http-equiv="refresh" content="0; url=/"></noscript>"""

# Apple's "Download on the App Store" badge, in Stonefold's section, inside the one link to its store page. The artwork
# is Apple's own (US English, black) and may not be changed, so its bytes are pinned; both sites serve the same file.
BADGE = "app-store-badge.svg"
BADGE_SHA256 = "a26fc5b38380272c92e9019a2eb8b45542a66814b3e2b203772db8904b9fb99f"
BADGE_TAG = ('<a class="store" href="https://apps.apple.com/app/id6840405495" rel="noopener noreferrer">'
             f'<img fetchpriority="high" decoding="sync" src="{BADGE}" width="132" height="44" alt="Download on the App Store"></a>')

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
    return bad if listed else ["PLACES was not found in script.js"]


def fetched(*addresses, into=None):
    """What curl got from each address, or None if any could not be read. With "into", saved there instead."""
    command = ["curl", "-sf", "--max-time", "90"]
    if into:
        command += ["--parallel", "--remote-name-all", "--output-dir", str(into)]
    got = subprocess.run(command + list(addresses), capture_output=True)
    return None if got.returncode else got.stdout


def pictures_match(docs=None):
    """Stonefold's pictures are copies of the ones on its own site: the same files, no more and no fewer."""
    folder, bad = HERE / STONEFOLD_PICTURES, []
    named = sorted(set(re.findall(re.escape(STONEFOLD_PICTURES) + r"([\w.-]+)", page)))
    kept = sorted(f.name for f in folder.glob("*") if f.is_file() and f.name != ".DS_Store")
    bad += [f"{STONEFOLD_PICTURES}{name} is not here" for name in named if name not in kept]
    bad += [f"{STONEFOLD_PICTURES}{name} is here, but the page does not use it" for name in kept if name not in named]
    with tempfile.TemporaryDirectory() as got:
        there = Path(docs) / "pictures" if docs else Path(got)
        if not docs and fetched(*(f"{STONEFOLD}pictures/{name}" for name in named), into=got) is None:
            return bad + [f"the pictures on {STONEFOLD} could not all be read, so they were not compared"]
        bad += [f"{STONEFOLD_PICTURES}{name} is not the picture on {docs or STONEFOLD}" for name in named
                if name in kept and (not (there / name).is_file() or (folder / name).read_bytes() != (there / name).read_bytes())]
    return bad


def badge_right(docs=None):
    """Apple's badge and the store link stand together, once, and the badge is Apple's file here and on the other site."""
    bad, rest = [], page.replace(BADGE_TAG, "", 1)
    if rest == page or BADGE in rest or "apps.apple.com" in rest:
        bad.append("the badge and the store link should stand together, once, written as BADGE_TAG has them")
    there = Path(docs) / BADGE if docs else None
    theirs = (there.read_bytes() if there.is_file() else None) if docs else fetched(STONEFOLD + BADGE)
    for where, got in (("here", (HERE / BADGE).read_bytes() if (HERE / BADGE).is_file() else b""), (f"on {docs or STONEFOLD}", theirs)):
        if hashlib.sha256(got or b"").hexdigest() != BADGE_SHA256:
            bad.append(f"{BADGE} {where} is missing, or isn't the artwork Apple supplied")
    return bad


def site_there(home):
    """The files stonefoldapp.com serves that are made from the ones here, by name, as they should be.
    "home" is its Home as it is now, for the lines that are its own (OWN_LINES)."""
    own = OWN_LINES.search(home)
    if not own:
        return None
    p = re.sub(r"[ \t]*<!--.*?-->\n?", "", page, flags=re.S)          # that site's pages carry no comments
    # There the page is Stonefold's: it opens with Stonefold printed, and the first lines and the list wait unseen
    # until they are asked for. So its headline is the page's first heading, and the one in those lines is not.
    p = p.replace("<h2>Your budget app", "<h1>Your budget app").replace('<span class="caret">.</span></h2>', '<span class="caret">.</span></h1>')
    p = re.sub(r'<h1 class="headline"(.*?)</h1>', r'<h2 class="headline"\1</h2>', p, flags=re.S)
    p = p.replace('<div id="intro">', '<div id="intro" hidden>')
    p = p.replace('href="#places">Skip to the list of places<', 'href="#screen">Skip to the page<')
    p = p.replace('<html lang="en">', '<html lang="en" data-guest>', 1)            # the mark both scripts go by
    p = p.replace(STONEFOLD_PICTURES, "/pictures/")                 # the pictures are that site's own
    p = p.replace(f'src="{BADGE}"', f'src="/{BADGE}"')               # and so is its copy of Apple's badge
    p = re.sub(re.escape(STONEFOLD) + r'(guide|privacy|support)/" rel="noopener noreferrer"', r'/\1/"', p)     # and so are these pages
    # That site doesn't name the owner, and Otto's links do. There they lead back here, to Otto.
    p = re.sub(r'href="https://github\.com/[^"]*" rel="noopener noreferrer"', 'href="#otto" data-cmd="otto"', p)
    p = p.replace(". Opens Otto's page on GitHub", "").replace('aria-label="Otto\'s page on GitHub"', 'aria-label="Otto"')
    # (A dot for each letter: a shorter line would wrap in another place, and all below it would jump.
    # Safari would break the line at a "/" beside a dot, never between a "/" and letters: \u2060 forbids that break.)
    p = re.sub(r"github\.com/([\w-]+)/", lambda m: "github.com/\u2060" + "•" * len(m[1]) + "/\u2060", p).replace("data-copy>", 'data-cmd="otto">')
    # A place opened in a new tab, or its address copied, leads to the real one: the address there is only "/".
    p = p.replace('href="#stonefold" data-cmd', 'href="/" data-cmd')
    p = re.sub(r'href="(#[a-z]+)" data-cmd', r'href="https://p3rk5.com/\1" rel="noopener noreferrer" data-cmd', p)
    # Its own first lines, icons, content rule (stricter: no "data:") and addresses.
    start, end = p.index("  <title>"), p.index("</head>") + len("</head>")
    made = {HOME: p[:start] + HEAD.format(own=own.group(0), look=LOOK) + p[end:],
            COPY + "index.html": p[:start] + HEAD.format(own=OLD_OWN, look="") + p[end:]}
    # The name Stonefold is cut out by a drawing written into the stylesheet as a "data:" address, which that
    # site's rule refuses. There the same drawing is a file.
    m = re.search(r'url\("data:image/svg\+xml,([^"]*)"\)', styles)
    made[COPY + "styles.css"] = styles[:m.start()] + 'url("/p3rk5/name.svg")' + styles[m.end():]
    made[COPY + "name.svg"] = unquote(m.group(1)) + "\n"
    return {**made, COPY + "script.js": script, COPY + "early.js": early}


def site_matches(docs=None):
    """stonefoldapp.com's Home is this page. Publish that site first, then this one."""
    where = docs or STONEFOLD

    def there(name):
        if docs:
            return (Path(docs) / name).read_bytes() if (Path(docs) / name).is_file() else None
        return fetched(f"{STONEFOLD}{name.removesuffix('index.html')}?check={hash(script + page) & 0xffffffff:x}")

    home = there(HOME)
    made = site_there(home.decode("utf-8")) if home else None
    if made is None:
        return [f"Home could not be read from {where}, or its own first lines are not there"]
    bad = []
    for name, mine in made.items():
        got = home if name == HOME else there(name)
        if got is None:
            bad.append(f"{name} could not be read from {where}")
        elif got != mine.encode("utf-8"):
            bad.append(f"{name} on {where} is not what this page makes")
    return bad + (["bring it up to date with --write-copy, and publish that site before this one"] if bad else [])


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
    docs = None
    for option in ("--there", "--write-copy"):
        if option in sys.argv[1:]:
            docs = Path(sys.argv[sys.argv.index(option) + 1])
            if not (docs / "CNAME").is_file():
                print(f"{docs} is not a site's docs folder")
                return 1
    if "--write-copy" in sys.argv[1:]:
        made = site_there((docs / HOME).read_text(encoding="utf-8"))
        if made is None:
            print(f"{docs / HOME} has none of the lines that are that site's own (its title to its canonical link)")
            return 1
        for name, text in made.items():
            (docs / name).write_text(text, encoding="utf-8")
            print(f"wrote {docs / name}")
        return 0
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
        ("Stonefold's pictures are stonefoldapp.com's", pictures_match(docs)),
        ("Apple's badge is whole, and in its place", badge_right(docs)),
        ("stonefoldapp.com's Home is this page", site_matches(docs)),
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
