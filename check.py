#!/usr/bin/env python3
"""Checks the site before it is published.

    python3 check.py               look at the files in this folder
    python3 check.py --live        also compare p3rk5.com with them (run it after publishing)
    python3 check.py --write-pages make the page at each app's address again, from index.html, with sitemap.xml and the
                                   words the guide's search reads

Only --write-pages changes anything. It ends with an error if anything is wrong. What only Stonefold's pages must keep to
is in checks/stonefold.py, and what only The Books I Keep's and Time to Sip's must is in checks/books_sip.py; both run
from here.
"""
import re
import struct
import subprocess
import sys
import tempfile
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple

sys.dont_write_bytecode = True
from checks import books_sip, stonefold  # noqa: E402

HERE = Path(__file__).resolve().parent
SITE = "https://p3rk5.com/"
# What a page may load. The front page draws one name from a picture written into its stylesheet, so it may also use
# "data:" pictures; the apps' other pages may not. Stonefold's may load its one font (checks/stonefold.py).
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; "
          "img-src 'self' data:; base-uri 'none'; form-action 'none'")
PLAIN_POLICY = POLICY.replace(" data:", "")
ICONS = ("favicon-32.png", "favicon.svg", "apple-touch-icon.png")


class App(NamedTuple):
    folder: str            # its address: p3rk5.com/<folder>/
    pages: tuple           # its other pages, in folders of their own inside that one
    icons: bool            # whether it has icons of its own there; otherwise its address wears p3rk5's


# The apps in APPS in script.js. The page at each one's address is made from index.html (see app_page), and from nothing
# else but its own lines: what the page is to a search engine or a link preview, from its title to its canonical link.
# Those are written there, and left as they are.
APPS = {
    "stonefold": App("stonefold", ("guide", "privacy", "support"), True),
    "mail": App("stonefoldmail", (), False),
    "otto": App("otto", (), False),
    "books": App("thebooksikeep", ("privacy", "support"), True),
    "sip": App("timetosip", ("privacy", "support"), True),
}
OWN_LINES = re.compile(r'<title>.*?<link rel="canonical"[^>]*>', re.S)
PICTURES = "pictures/"
LOST = "404.html"
OLD_SITES = r"(?:stonefoldapp|thebooksikeep|timetosip)\.com"   # they only lead here now
# The front page's address, and support's with a subject that says which app the mail is about. Which app's page may have
# which is each app's own check.
MAIL = {"mailto:hello@p3rk5.com"}.union(stonefold.SUPPORT, *map(stonefold.mail_links, books_sip.NAMES.values()))
# A comma, up to four words, then "and" or "or": how a list of three or more looks when its last comma is missing. These
# look the same and are not such lists.
SHORT_LIST = re.compile(r",\s+((?:(?!(?:and|or)\b)[^\s,.;:!?()]+\s+){1,4}(?:and|or))\s")
NOT_LISTS = set("""
Drank water and
Where It Went and
compare planned and
for iPhone and
in person or
not us and
on Today and
on iPhone and
on your devices and
on your iPhone or
open Settings and
purchased or
so we can’t promise or
so your iPhone and
the cleared and
the light or
then the day’s counts and
today’s and
touch and
we receive your address and
which keeps today and
who runs this website and
with each month’s total and
with its picture and
“tide” or
""".strip().split("\n"))
# In this folder, but not part of the site. (GitHub Pages serves them all the same.)
NOT_PAGES = ("README.md", "CLAUDE.md", "check.py", "checks/", ".gitignore", ".nojekyll", "CNAME")

page, styles, script, look = ((HERE / name).read_text(encoding="utf-8") for name in ("index.html", "styles.css", "script.js", "look.js"))


class Page(HTMLParser):
    """Collects what the checks below ask about."""

    def __init__(self, text):
        super().__init__()
        self.ids, self.places, self.commands = [], [], set()
        self.loads, self.links, self.pictures, self.inline, self.policy = [], [], [], [], None
        self.meta, self.canonical, self.title = {}, None, ""
        self.section, self.words, self.section_words, self.inside, self.h1 = "", [], {}, "", []
        self.attribute_words = []
        self.feed(text)

    def say(self, words):
        self.words.append(words)
        self.section_words.setdefault(self.section, []).append(words)

    def handle_starttag(self, tag, pairs):
        a = dict(pairs)
        line = self.getpos()[0]
        self.inside = tag if tag in ("title", "script") else ""
        if tag == "section" and "data-place" in a:
            self.section = a.get("id")
            self.places.append(a.get("id"))
        if tag == "h1":
            self.h1.append(self.section)
        if a.get("id"):
            self.ids.append(a["id"])
        if a.get("data-cmd"):
            self.commands.add(a["data-cmd"])
        if a.get("http-equiv", "").lower() == "content-security-policy":
            self.policy = a.get("content")
        if tag == "meta":
            self.meta[a.get("property") or a.get("name")] = a.get("content") or ""
        if tag == "style" or (tag == "script" and not a.get("src")):
            self.inline.append(f"line {line}: <{tag}> written into the page")
        self.inline += [f"line {line}: {name}=\"…\" on <{tag}>" for name in a
                        if name == "style" or name.startswith("on")]
        # A link a visitor follows may go anywhere. A file the page loads by itself may not.
        if tag == "link":
            if a.get("rel") == "canonical":
                self.canonical = a.get("href")
            else:
                self.loads.append((line, a.get("href")))
        if tag == "a":
            self.links.append((line, a.get("href") or ""))
        if tag == "img":
            self.pictures.append((line, a))
        self.loads += [(line, a[name]) for name in ("src", "poster") if a.get(name)]
        # A srcset names several files, each followed by its width.
        self.loads += [(line, part.split()[0]) for part in a.get("srcset", "").split(",") if part.strip()]
        for name in ("alt", "aria-label"):
            if a.get(name):
                self.say(a[name])
                self.attribute_words.append(a[name])

    def handle_endtag(self, tag):
        self.inside = ""
        if tag == "section":
            self.section = ""

    def handle_data(self, data):
        if self.inside == "title":
            self.title += data
        elif self.inside != "script":
            self.say(data)


def app_page(app, own):
    """The page at an app's address: the front page, opened with that app. "own" is its own lines."""
    p = re.sub(r"[ \t]*<!--.*?-->\n?", "", page, flags=re.S)
    # There the page is the app's, so with scripts off its section comes first. For a search engine its headline is the
    # page's main heading, and the one in the first lines comes second. They look as they do on the front page.
    p = re.sub(r'<h1 class="headline"(.*?)</h1>', r'<h2 class="headline"\1</h2>', p, flags=re.S)
    mine = re.search(rf'[ \t]*<section class="entry place(?: wide)?" id="{app}" data-place>.*?</section>\n+', p, re.S).group(0)
    p = p.replace(mine, "")
    shelf = re.search(r'<div id="shelf">\n+', p)
    p = p[:shelf.end()] + re.sub(r"<h2( class=\"app-head\")?>(.*?)</h2>", r"<h1\1>\2</h1>", mine, count=1) + p[shelf.end():]
    p = p.replace('<html lang="en">', f'<html lang="en" data-app="{app}">', 1)            # the mark script.js goes by
    if APPS[app].icons:
        for name in ICONS:
            p = p.replace(f'href="/{name}"', f'href="/{APPS[app].folder}/{name}"')
    p = OWN_LINES.sub(lambda _: own, p, count=1)
    return p.replace("<!doctype html>", '<!doctype html>\n<!-- Made from /index.html by "python3 check.py --write-pages". Only the lines from the title to the canonical link are written here. -->', 1)


def sitemap():
    rows = "".join(f"<url><loc>{SITE}{name.removesuffix('index.html')}</loc></url>\n" for name in read_by_people())
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + rows + "</urlset>\n")


def read_by_people():
    """The pages a search may list: the front page, each app's address, and its other pages. (/koi/ is left out: nothing
    links to it.)"""
    names = ["index.html"]
    for app in APPS.values():
        names += [f"{app.folder}/index.html", *(f"{app.folder}/{name}/index.html" for name in app.pages)]
    return names


def write_pages():
    fine = True
    for app, (folder, _, _) in APPS.items():
        file = HERE / folder / "index.html"
        own = OWN_LINES.search(file.read_text(encoding="utf-8")) if file.is_file() else None
        if not own:
            print(f"{folder}/index.html has none of its own lines (its title to its canonical link): write those first")
            fine = False
            continue
        file.write_text(app_page(app, own.group(0)), encoding="utf-8")
        print(f"wrote {folder}/index.html")
    (HERE / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    print("wrote sitemap.xml")
    (stonefold.SITE / "guide" / "search-index.js").write_text(stonefold.guide_index_text(stonefold.SITE), encoding="utf-8")
    print("wrote stonefold/guide/search-index.js")
    return 0 if fine else 1


def found(pattern, text, name, flags=0):
    return [f"{name} line {text.count(chr(10), 0, m.start()) + 1}: {m.group(0).strip()}"
            for m in re.finditer(pattern, text, flags)]


def published():
    """Every file of the site, by its name here."""
    names = subprocess.run(["git", "-C", str(HERE), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True).stdout.split("\n")
    return [n for n in names if n and not n.startswith(NOT_PAGES) and (HERE / n).is_file()]


def script_names():
    return [n for n in published() if n.endswith(".js")]


def script_runs():
    bad = []
    for name in script_names():
        try:
            run = subprocess.run(["node", "--check", str(HERE / name)], capture_output=True, text=True)
        except FileNotFoundError:
            return ["node is not installed, so the scripts were not checked"]
        bad += [] if run.returncode == 0 else [run.stderr.strip()]
    return bad


def in_scripts(pattern, names=None):
    return [b for name in names or script_names() for b in found(pattern, (HERE / name).read_text(encoding="utf-8"), name)]


def policy_kept(pages):
    """Each page's own rule about what it may load, and nothing in a page that the rule would block."""
    bad = []
    front = {"index.html", *(f"{app.folder}/index.html" for app in APPS.values())}
    for name, p in pages.items():
        rule = POLICY if name in front else stonefold.CSP if name.startswith("stonefold/") else PLAIN_POLICY
        bad += [] if p.policy == rule else [f"{name}: the Content-Security-Policy is {p.policy}"]
        bad += [f"{name} {problem}" for problem in p.inline]
    return bad


def file_at(address):
    """The file an address on this site stands for."""
    path = re.split(r"[?#]", address, maxsplit=1)[0].lstrip("/")
    return HERE / (path + "index.html" if path == "" or path.endswith("/") else path)


def own_files_only(pages):
    """The same page is served from several folders, so every address in it starts with "/"."""
    bad = []
    for name, p in pages.items():
        for line, address in p.loads:
            if re.match(r"(https?:)?//", address or "") or not (address or "").startswith("/"):
                bad.append(f"{name} line {line} loads {address}")
            elif not file_at(address).is_file():
                bad.append(f"{name} line {line} loads {address}, which is not here")
    for name in published():
        if name.endswith(".css"):
            bad += found(r"@import[^;]*|url\(\s*(?!['\"]?(?:data:|/stonefold/fonts/|#))[^)]*\)", (HERE / name).read_text(encoding="utf-8"), name)
    return bad + in_scripts(r"\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|import)\s*\(")


def links_lead_somewhere(pages):
    """Every link to this site finds its page, and its place on that page. None goes to an app's old site."""
    bad = []
    for name, p in pages.items():
        for line, address in p.links:
            if address.startswith(("/", "#")) and not address.startswith("//"):
                target = name if address.startswith("#") else str(file_at(address).relative_to(HERE))
                part = address.partition("#")[2]
                if not (HERE / target).is_file() or part and part not in (pages[target].ids if target in pages else ()):
                    bad.append(f"{name} line {line}: {address} leads nowhere")
            elif address.startswith("mailto:"):
                bad += [] if address in MAIL else [f"{name} line {line}: {address}"]
            elif not address.startswith("https://") or re.match(rf"https://(?:www\.)?(?:{OLD_SITES}|p3rk5\.com)", address):
                bad.append(f"{name} line {line}: {address}")
    return bad


def keeps_nothing():
    """The front page's script keeps nothing. look.js and the theme key keep one word, the look, on three apps' pages."""
    bad = in_scripts(r"document\.cookie|sessionStorage|indexedDB|\bcaches\b")
    bad += in_scripts(r"localStorage", [n for n in script_names() if n not in ("look.js", "pages/theme.js")])
    for name, word in (("pages/theme.js", "saved"), ("look.js", 'root.getAttribute("data-theme") === "light" ? "frost" : "tide"')):
        kept = sorted(re.findall(r"localStorage\.(.*?);\n", (HERE / name).read_text(encoding="utf-8")))
        if kept != ['getItem("theme")', f'setItem("theme", {word})']:
            bad.append(f"{name}: {kept}")
    folders = "|".join(app.folder for app in APPS.values() if app.pages)
    if f"/^\\/(?:{folders})\\//" not in look:
        bad.append(f"look.js should keep the look at {folders}, and nowhere else")
    return bad


def lists_have_last_comma(pages):
    """A list of three or more has a comma before its "and" or "or" (the owner, 2026-12-31): "iPhone, iPad, and Mac"."""
    bad = []
    for name, p in pages.items():
        text = re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>", "", (HERE / name).read_text(encoding="utf-8"), flags=re.S)
        # Words marked inside a sentence belong to it; any other tag ends one.
        text = re.sub(r"</?(?!(?:a|b|em|strong|span|code|kbd|mark)\b)[^>]*>", "\n.\n", text)
        told = [unescape(re.sub(r"<[^>]*>", "", text)), p.title, *p.meta.values(), *p.attribute_words]
        bad += [f"{name}: “{m.group(0).strip()}” needs a comma before its last word, or a line in NOT_LISTS"
                for words in told for m in SHORT_LIST.finditer(words) if " ".join(m.group(1).split()) not in NOT_LISTS]
    bad += [f"script.js: “{m.group(0).strip()}” needs a comma before its last word, or a line in NOT_LISTS"
            for words in re.findall(r"'((?:[^'\\\n]|\\.)*)'", re.sub(r"/\*.*?\*/", "", script, flags=re.S))
            for m in SHORT_LIST.finditer(words) if m.group(1) not in NOT_LISTS]
    return list(dict.fromkeys(bad))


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


def places_match(pages):
    """A place needs a section, something to tap, and a line in PLACES."""
    p = pages["index.html"]
    m = re.search(r"const PLACES = \[(.*?)\n\s*\];", script, re.S)
    listed = re.findall(r"\[\s*'([\w-]+)'", m.group(1)) if m else []
    bad = [f"{name} is in PLACES but has no section in index.html" for name in listed if name not in p.places]
    bad += [f"{name} has a section but is not in PLACES in script.js" for name in p.places if name not in listed]
    bad += [f"{name} has nothing to tap" for name in p.places if name not in p.commands]
    for name, q in pages.items():
        bad += [f"{name}: id \"{i}\" is used twice" for i in sorted({i for i in q.ids if q.ids.count(i) > 1})]
    return bad if listed else ["PLACES was not found in script.js"]


def apps_match(pages):
    """script.js gives each app the address, title and icons its page has, and that page is the front page opened there."""
    m, bad = re.search(r"const APPS = new Map\(\[(.*?)\n\s*\]\);", script, re.S), []
    there = {word: (folder, title, icons == "true") for word, folder, title, icons
             in re.findall(r"\['(\w+)', \['/([\w-]+)/', '([^']*)', (true|false)\]\]", m.group(1))} if m else {}
    mine = {word: (app.folder, pages[f"{app.folder}/index.html"].title, app.icons) for word, app in APPS.items()}
    bad += [f"APPS in script.js says {there.get(word)} of {word}, and its page {mine.get(word)}" for word in {**there, **mine} if there.get(word) != mine.get(word)]
    if f"const FRONT = '{pages['index.html'].title}';" not in script:
        bad.append("FRONT in script.js is not the front page's title")
    for word, app in APPS.items():
        name = f"{app.folder}/index.html"
        text = (HERE / name).read_text(encoding="utf-8")
        own = OWN_LINES.search(text)
        if not own or text != app_page(word, own.group(0)):
            bad.append(f"{name} is not what index.html makes: run python3 check.py --write-pages")
        if pages[name].h1 != [word]:
            bad.append(f"{name}: its one h1 is the app's own, not {pages[name].h1}")
        bad += [f"/{app.folder}/{icon} is not here" for icon in ICONS if app.icons and not (HERE / app.folder / icon).is_file()]
    return bad


def addresses_match(pages):
    """Each page names its own address, the sitemap lists the pages, and the not-found page stays out of searches."""
    bad = []
    for name in read_by_people():
        address, p = SITE + name.removesuffix("index.html"), pages[name]
        if p.canonical != address or p.meta.get("og:url") != address:
            bad.append(f"{name} does not name its own address, {address}")
        picture = p.meta.get("og:image", "")
        if not picture.startswith(SITE) or not (HERE / picture.removeprefix(SITE)).is_file():
            bad.append(f"{name} has no link picture")
        if "robots" in p.meta:
            bad.append(f"{name} asks a search engine something")
    if pages[LOST].meta.get("robots") != "noindex" or pages[LOST].canonical:
        bad.append(f"{LOST} should be kept out of searches")
    if (HERE / "sitemap.xml").read_text(encoding="utf-8") != sitemap():
        bad.append("sitemap.xml is not the site's pages: run python3 check.py --write-pages")
    if f"Sitemap: {SITE}sitemap.xml" not in (HERE / "robots.txt").read_text():
        bad.append("robots.txt does not name the sitemap")
    security = (HERE / ".well-known/security.txt").read_text()
    if f"Canonical: {SITE}.well-known/security.txt" not in security or f"Policy: {SITE}stonefold/support/#security" not in security:
        bad.append("security.txt does not name its own address and where the policy is")
    return bad


def size(file):
    """A picture's real size, read from the file."""
    data = file.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    at = 2
    while at < len(data):
        kind, length = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
        if 0xC0 <= kind <= 0xCF and kind not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[at + 5:at + 9])
            return width, height
        at += 2 + length
    return None


def pictures_right(pages):
    """The pictures kept here are the ones the page uses, each the size written, with words for it and nothing extra."""
    named = set(re.findall(re.escape(PICTURES) + r"[\w-]+/[\w.-]+", page))
    kept = {n for n in published() if n.startswith(PICTURES)}
    bad = [f"{name} is not here" for name in sorted(named - kept)] + \
          [f"{name} is here, but the page does not use it" for name in sorted(kept - named)]
    for name, p in pages.items():
        for line, a in p.pictures:
            file = file_at(a.get("src", ""))
            if not a.get("alt"):
                bad.append(f"{name} line {line}: a picture with no words for it")
            if file.is_file() and size(file) != (int(a.get("width", 0)), int(a.get("height", 0))):
                bad.append(f"{name} line {line}: {a['src']} is {size(file)}, not the size written")
    for name in published():
        if name.endswith((".jpg", ".png")):
            data = (HERE / name).read_bytes()
            bad += [f"{name} carries {mark.decode()} data" for mark in (b"Exif", b"ns.adobe.com", b"tEXt", b"iTXt") if mark in data]
    return bad


def stonefold_right():
    return [f"{name}: {problem}" for name, problems in stonefold.check_site(stonefold.SITE).items() for problem in problems]


def books_and_sip_right(pages):
    bad = books_sip.tide_matches() + books_sip.words_readable()
    for word in ("books", "sip"):
        app, said = APPS[word], {}
        for name in (f"{app.folder}/index.html", *(f"{app.folder}/{other}/index.html" for other in app.pages)):
            p = pages[name]
            words = p.section_words.get(word, []) if name == f"{app.folder}/index.html" else p.words
            said[name] = " ".join([*words, p.title, p.meta.get("description", ""), p.meta.get("og:title", "")])
        bad += books_sip.words_allowed(word, said)
        for name in app.pages:
            p = pages[f"{app.folder}/{name}/index.html"]
            bad += [f"{app.folder}/{name}/ line {line}: {address}" for line, address in p.links if address.startswith("mailto:") and address not in stonefold.mail_links(books_sip.NAMES[word])]
        links = [address for _, address in pages[f"{app.folder}/index.html"].links]
        bad += [f"{app.folder}/ has no link to its {name} page" for name in app.pages if f"/{app.folder}/{name}/" not in links]
    return bad


def owner_unnamed():
    """The owner's name stays out of the files. It is read from this Mac, never written here."""
    try:
        name = subprocess.run(["id", "-F"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return []
    parts = [part for part in re.findall(r"[^\W\d_]+", name) if len(part) > 3]
    bad = []
    for n in published() + [str(f.relative_to(HERE)) for f in (*HERE.glob("*.md"), *HERE.glob("*.py"), *HERE.glob("checks/*.py"))]:
        if not n.endswith((".html", ".css", ".js", ".py", ".md", ".txt", ".xml", ".svg")):
            continue
        # Otto's links hold the GitHub account's name, which is part of where its code is.
        text = re.sub(r"github\.com/[\w-]+/", "", (HERE / n).read_text(encoding="utf-8"))
        bad += [f"{n} has the owner's name" for part in parts if re.search(rf"\b{part}", text, re.I)]
    return bad


def live_matches():
    """p3rk5.com serves every file of the site as it is here, and its not-found page for an address that isn't there."""
    bad, names = [], published()
    with tempfile.TemporaryDirectory() as got:
        ask = ["curl", "-s", "--max-time", "90", "--parallel", "-w", "%{filename_effective} %{http_code}\n"]
        for i, name in enumerate([*names, "stonefold/no-such-page/"]):
            # The made-up ending gets past any saved copy on the way.
            stamp = f"?check={hash((HERE / name).read_bytes()) & 0xffffffff:x}" if i < len(names) else ""
            ask += ["-o", f"{got}/{i}", f"{SITE}{name.removesuffix('index.html')}{stamp}"]
        codes = dict(line.rsplit(" ", 1) for line in subprocess.run(ask, capture_output=True, text=True).stdout.splitlines())
        for i, name in enumerate(names):
            file = Path(got) / str(i)
            if name == LOST:
                continue
            if codes.get(str(file)) != "200" or not file.is_file():
                bad.append(f"{name} could not be read from {SITE}")
            elif file.read_bytes() != (HERE / name).read_bytes():
                bad.append(f"{name} on {SITE} is not the one in this folder")
        lost = Path(got) / str(len(names))
        if codes.get(str(lost)) != "404" or lost.read_bytes() != (HERE / LOST).read_bytes():
            bad.append(f"an address that isn't there doesn't get {LOST}")
    return bad


def main():
    if "--write-pages" in sys.argv[1:]:
        return write_pages()
    names = [n for n in published() if n.endswith(".html") and not n.startswith("koi/")]
    pages = {name: Page((HERE / name).read_text(encoding="utf-8")) for name in names}
    missing = [name for name in [*read_by_people(), LOST] if name not in pages]
    if missing:
        sys.exit("not here: " + ", ".join(missing))
    checks = [
        ("The scripts have no errors", script_runs()),
        ("Each page's privacy rule is whole", policy_kept(pages)),
        ("The site loads only its own files", own_files_only(pages)),
        ("Every link leads somewhere", links_lead_somewhere(pages)),
        ("Nothing is kept but the look, and only on three apps' pages", keeps_nothing()),
        ("Every list has its last comma", lists_have_last_comma(pages)),
        ("No test code is left in", no_test_code()),
        ("The two light colour blocks match", light_colours_match()),
        ("Every place is wired up", places_match(pages)),
        ("Each app's address opens as the front page does", apps_match(pages)),
        ("Addresses, sitemap, robots and security.txt agree", addresses_match(pages)),
        ("The pictures are the ones used, and carry nothing extra", pictures_right(pages)),
        ("Stonefold's pages keep its rules", stonefold_right()),
        ("The Books I Keep's and Time to Sip's keep theirs", books_and_sip_right(pages)),
        ("The owner is not named", owner_unnamed()),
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
