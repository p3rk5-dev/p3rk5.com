#!/usr/bin/env python3
"""Checks Stonefold's pages: its guide, privacy and support, and what the front page says of it. Standard library only.

    python3 checks/stonefold.py              check them (check.py, one folder up, runs this too)
    python3 checks/stonefold.py --self-test  prove each rule can fail

It fails if a page could track a reader, load anything from another site, run any script but the ones pinned below, or
say something the house rules (HOUSE-RULES.md section 4, in Stonefold's own folder on the owner's Mac) don't allow yet.
Until 2026-12-30 these pages were a site of their own, stonefoldapp.com, and this file was that repo's scripts/check.py.
That repo's CLAUDE.md still tells how each rule came about.
"""

import hashlib
import json
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent      # the whole site
SITE = ROOT / "stonefold"                          # Stonefold's part of it
HERE = "/stonefold/"                               # where that part is, in an address

# No page names the company that first ran the site (dissolved on 2026-12-21), or any "LLC", and none names the owner: the
# footer says "© 2026 p3rk5", the name he publishes under, and the privacy page's last line names p3rk5 as the one who runs
# the website. The company's name is written here in two pieces, so that it is nowhere in this repository.
OLD_COMPANY = "Stonefold " + "Labs"
NO_COMPANY_NAME = rf"\b{OLD_COMPANY}\b|\bL\.?L\.?C\b"

# Every page carries a canonical link to its own address there. (sitemap.xml is checked by check.py.)
ADDRESS = "https://p3rk5.com"

CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'"

# The one font file (the owner, 2026-11-21: "Draw our own heading font from the logo"): Stonefold Display, drawn from the
# wordmark's own letters (scripts/build-font.py makes it), served from this site, and the only font file there is. Its
# exact contents are pinned here like theme.js's: rebuild it, look at it, then put its SHA-256 here
# (shasum -a 256 stonefold/fonts/stonefold-display.woff2). The CSP's font-src 'self' is the one loosening, for this file.
FONT_FILE = "stonefold/fonts/stonefold-display.woff2"
FONT_SHA256 = "0ef56dda3ff383098785cfd11e1c1853f3771baaacc1df472fcea3c9cb08dfdb"
FONT_FACE = """@font-face {
  font-family: "Stonefold Display";
  src: url("/stonefold/fonts/stonefold-display.woff2") format("woff2");
  font-display: swap;
}"""

# The site's first script: the theme key's, once the theme picker's (the owner, 2026-11-12 for the light and dark switch; 2026-11-18 for
# every theme the app has). Its exact contents are pinned here, so a change to it is always a decision:
# read the new file, then put its SHA-256 here (shasum -a 256 pages/theme.js). Every app's pages share it.
THEME_JS = "/pages/theme.js"
THEME_JS_SHA256 = "0ad25bd449051ffa0e92565fc964db419a724bf55ed22f63903b1ae4bed88552"
# The moving dots behind every page (the owner, 2026-12-18: "can you add the background affect like on p3rk5.com?"):
# a script on every page that makes one canvas and draws on it, the dots stirred by the reader's pointer as on
# p3rk5.com. It is pinned like theme.js, and may reach no network, keep nothing, and make nothing but a canvas.
BACKDROP_JS = "/pages/backdrop.js"
BACKDROP_JS_SHA256 = "ed632ed27e2100d8384de42790d65818634bab23d191edd8d20e4e24fb4531f7"
PAGE_SCRIPTS = [THEME_JS, BACKDROP_JS]
# What keeps the look at the apps' own addresses and on their other pages the same. The front page keeps nothing, so this
# script of our own reads the word theme.js keeps and writes it when the reader changes the look at an app's address. It
# runs there and on the front page, never on the pages here. Pinned like theme.js, and it may keep that one word only.
LOOK_JS = "/look.js"
LOOK_JS_SHA256 = "4b52ad643ae0dd76d27724de18810947db73adce03a4f8e3affcb7f96ff75b95"
# The cursor's blink in the stylesheet (the owner, the same message: "can you make the cursor thing after stonefold blink
# like on p3rk5.com?"), word for word, with its stop for anyone who asks for less motion. Any animation but this
# and PULSE is refused.
BLINK = """.cur {
  animation: blink 1.1s steps(1, end) infinite;
}

@keyframes blink {
  0%, 49% { opacity: 1; }
  50%, 100% { opacity: 0; }
}

@media (prefers-reduced-motion: reduce) {
  .cur { animation: none; }
}"""
# The pulse of the dot by the price (the owner, 2026-12-19: "can you make this green dot pulse like it does on
# p3rk5.com?"), word for word, with its stop for anyone who asks for less motion.
PULSE = """.counts .dot {
  animation: pulse 2.4s ease-out infinite;
}

@keyframes pulse {
  0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--a2) 55%, transparent); }
  70%, 100% { box-shadow: 0 0 0 0.5625rem transparent; }
}

@media (prefers-reduced-motion: reduce) {
  .counts .dot { animation: none; }
}"""
# The guide's search (the owner, 2026-11-21: "Yes, build search"): a second script and its data file, on the guide's
# pages only. The script is pinned like theme.js, and may do no more than make a box, read the index and list links; the
# index is checked against the pages it holds, word for word, so it can never say what a page doesn't.
SEARCH_JS = "/stonefold/guide/search.js"
SEARCH_INDEX_JS = "/stonefold/guide/search-index.js"
SEARCH_JS_SHA256 = "329e06171a7ea53dd9fb7d9fb7d951b4d828ee000cf215f34ad80adbaedc8721"
GUIDE_SCRIPTS = PAGE_SCRIPTS + [SEARCH_INDEX_JS, SEARCH_JS]
# The Questions page had a search of its own (2026-11-22) until the owner had Questions and How it works folded into the
# guide (2026-11-25: "Can we combine questions into guide ..."); the guide's one search now finds them too.
ALLOWED_SCRIPTS = set(GUIDE_SCRIPTS)
# The theme key (the owner, 2026-12-19, to the plan that matched this site's frame to p3rk5.com's: "Build website
# preview"). The site has two themes, Tide and Frost, since 2026-12-18 ("we are just going to have tide and frost as
# themes from here on out"), so the picker, one button that opened a menu with a button for each theme, on Home only
# since 2026-11-22, became one plain key that changes one theme for the other, as p3rk5.com's "theme" key does. It is
# the last key of the bar on every page a person reads, and the only button a page may hold.
THEME_KEY = "theme-toggle"


def mail_links(app):
    """The only mail links an app's own pages may have. Every app shares one address, so each link fills in a subject that
    says what the mail is and which app it is about (the owner, 2026-12-31: "it is important to know where the email came
    from"), as Stonefold's own Write to Support, Suggest a Feature and Report a Problem do. Every sign in it is encoded: a
    bare & would end the subject at "Stonefold: Budget"."""
    kinds = ("Support", "Feature request", "Problem report", "Security")
    return {f"mailto:support@p3rk5.com?subject={quote(f'{kind} – {app}', safe='')}" for kind in kinds}


SUPPORT = mail_links("Stonefold: Budget & Planner")

# Every link that leaves the site is listed here, so a new one is a decision.
OUTSIDE_LINKS = {
    "https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement",
    # Questions (the owner's yes of 2026-11-24 to the buyers' answers, Batch 4): Apple's page on iCloud's encryption,
    # quoted beside the comparison with Apple's apps, and where Apple takes refund requests, with its page on them.
    "https://support.apple.com/en-us/102651",
    "https://support.apple.com/en-us/118223",
    "https://reportaproblem.apple.com/",
}

# The only files that may be published. A .jpg is a picture of the app (the owner, 2026-11-13),
# and lives only under /pictures/, never here.
# .png and .ico are the company's mark as pictures (the owner, 2026-11-18: "add the PNG and icon set"): the tab icon,
# the home-screen icon and the mark at a few sizes, from the app's docs/brand, with nothing but the picture in them.
ALLOWED_FILES = {".html", ".css", ".svg", ".js", ".png", ".ico", ".woff2"}
SCREENSHOTS = "/pictures/stonefold/"

FORBIDDEN_TAGS = {
    "iframe", "frame", "object", "embed", "form", "input", "textarea",
    "select", "video", "audio", "track", "canvas", "base", "style", "noscript",
}

# House rules §4. Each entry: (pattern, why). Matched against the words a reader sees
# and the page's title and description, without regard to case.
NOT_YET = [
    # May never be claimed.
    (r"never leaves?", "house rules §4: 'never leaves your device' is false once sync is on"),
    (r"apple can.?t see", "house rules §4: may not be claimed"),
    (r"bank.level|military.grade|unhackable|100 ?% secure|audited|anonymous", "house rules §4: may not be claimed"),
    # "Recovery sheet" is the app's own name for the page a person prints (SPEC §4); nothing else may start "recover".
    (r"\brecover(?!y sheet)|\breset\b|\brestore", "house rules §4: nothing may suggest we can recover what a person lost"),
    (r"\bonly you\b", "house rules §4: by default anyone who can unlock the device can open the app"),
    (r"secure enclave|secure hardware", "SPEC §4: no claim about the device's hardware until builds are signed"),
    (r"free updates|lifetime|forever", "house rules §4: may not be claimed"),
    # Sharing is allowed only after it ships, and the privacy label's words only once it is live.
    # (Launch branch, 2026-11-21: the sync wording is allowed here, because sync ships with the app, with the claims
    # SPEC §6 lets it make: end-to-end encrypted, only your devices hold the key, through your own iCloud, no servers of ours.
    # The owner lifted SPEC §6's "after sync ships" limit for his review of the site, 2026-11-21: "Please make the launch day
    # website live so that it can be reviewed." The app came out, with sync, on 2026-12-29.)
    # Apple's own two feature names, written as Apple writes them, are let through (2026-12-29, launch day: the store page
    # lists Family Sharing, and the guide's family answer says so).
    (r"(?<!(?-i:Family ))(?<!(?-i:Purchase ))\bsharing\b", "house rules §4: sharing wording waits until it ships"),
    (r"data not collected", "the store's label is live since 2026-12-29; saying so on a page is the owner's to add"),
    # The app came out on 2026-12-29 as 1.0. The owner took the store button off the same day, until 1.0.1 is out.
    (r"download|available (on|now|in|for)|app store|testflight|\bbuy\b|\bget it\b|pre.?order|coming soon", "no page names or links the store until 1.0.1 is out (the owner, 2026-12-29)"),
    # The one price is the owner's, 2026-11-25 ("Yes, $29.99", after the price research; $24.99 from 2026-11-18 until then):
    # $29.99, paid once, for iPhone, iPad and Mac together.
    (r"\$(?!29\.99(?!\d))\s?\d|[€£]\s?\d", "no price on the site but the owner's one: $29.99"),
    # Apple's page of which iPhones run iOS 26 has not been read in full (SPEC §7).
    (r"iphone (\d|se\b|air\b|pro\b)|macbook|\bimac\b|mac (mini|pro|studio)", "no iPhone or Mac is named by model"),
    # The five apps' names went with the five apps (the owner, 2026-11-13). The app is Stonefold. The plain word
    # "bellwether", the sheep the rest of the flock follows, may be written in lower case (the owner, 2026-11-22: "use
    # bellwether", for the story in About); "Bellwether" as a name, and Bellwether Budget, may not.
    (r"(?-i:Bellwether)|bellwether budget|teasel|croft", "a retired name: the app is Stonefold"),
]

# The game inside the app is named on the site only by the owner's own line (house rules §11).
FLOCK_LINE = "There is a small flock in here somewhere."


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems = []
        self.words = []
        self.links = []
        self.pictures = []
        self.scripts = 0
        self.script_srcs = []
        self.refresh = None
        self.canonical = None
        self.canonicals = 0
        self.buttons = 0
        self._in_script = False
        self.ids = set()
        self.headings = []
        self.h1 = 0
        self.lang = None
        self.title = ""
        self.description = None
        self.csp = None
        self.viewport = False
        self.referrer = None
        self.landmarks = set()
        self._in_title = False
        self._in_head = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in FORBIDDEN_TAGS:
            self.problems.append(f"<{tag}> is not allowed")
        for name, value in attrs:
            if name.startswith("on"):
                self.problems.append(f"<{tag} {name}=…>: no event handlers")
            if name == "style":
                self.problems.append(f"<{tag} style=…>: no inline styles")
            if name in ("poster", "data", "action", "background", "ping"):
                self.problems.append(f"<{tag} {name}=…>: nothing is loaded or posted")
            if name in ("src", "srcset") and (tag, name) not in (("img", "src"), ("img", "srcset"), ("source", "srcset"), ("script", "src")):
                self.problems.append(f"<{tag} {name}=…>: nothing is loaded or posted")
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "head":
            self._in_head = True
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = (a.get("name") or "").lower()
            equiv = (a.get("http-equiv") or "").lower()
            if equiv == "content-security-policy":
                self.csp = a.get("content")
            elif equiv == "refresh":
                self.refresh = a.get("content") or ""
            elif equiv:
                self.problems.append(f"<meta http-equiv={equiv}> is not allowed")
            if name == "description":
                self.description = a.get("content") or ""
            if name == "viewport":
                self.viewport = True
            if name == "referrer":
                self.referrer = a.get("content")
        elif tag == "link":
            rel = (a.get("rel") or "").lower()
            href = a.get("href") or ""
            if rel == "canonical":
                self.canonical = href
                self.canonicals += 1
                # Written in full, with the site's address; checked as the page it names.
                if href.startswith(ADDRESS + "/"):
                    href = href[len(ADDRESS):]
            elif rel not in ("stylesheet", "icon", "apple-touch-icon"):
                self.problems.append(f"<link rel={rel!r}>: only the stylesheet and the icons")
            if not href.startswith("/") or href.startswith("//"):
                self.problems.append(f"<link href={href!r}>: must be a file of this site")
            else:
                self.links.append((href, a))
        elif tag == "script":
            # Only the switch, loaded from this site, with nothing written inside the tag.
            self._in_script = True
            self.scripts += 1
            self.script_srcs.append(a.get("src"))
            if attrs != [("src", a.get("src"))] or a.get("src") not in ALLOWED_SCRIPTS:
                self.problems.append(f"<script>: the only scripts are <script src=\"{THEME_JS}\"></script>, <script src=\"{BACKDROP_JS}\"></script>, and, on the guide's pages, its search")
        elif tag == "button":
            self.buttons += 1
            if a.get("id") != THEME_KEY:
                self.problems.append(f"<button>: the only button is the theme key, <button id={THEME_KEY}>")
            else:
                if a.get("type") != "button" or not a.get("aria-label"):
                    self.problems.append(f"<button id={THEME_KEY}> needs type=button and an aria-label")
                if "hidden" not in a:
                    self.problems.append("the theme key must start hidden, so it is never a dead button without the script")
        elif tag in ("img", "source"):
            # The company's mark, from this site only. One file per picture: no lists, no sizes.
            file = a.get("src" if tag == "img" else "srcset") or ""
            if not file.startswith("/") or file.startswith("//") or " " in file or "," in file:
                self.problems.append(f"<{tag}> {file!r}: a picture must be one file of this site")
            else:
                self.pictures.append(file)
            # A smaller copy of a picture of the app may be offered (the owner, 2026-12-15, item 4: "a smaller size
            # offered"): an img's srcset lists files of this site only, each with a width like "1000w", and nothing else.
            if tag == "img" and a.get("srcset"):
                for entry in a["srcset"].split(","):
                    parts = entry.split()
                    if len(parts) != 2 or not re.fullmatch(r"/pictures/stonefold/[\w.-]+\.jpg", parts[0]) or not re.fullmatch(r"\d+w", parts[1]):
                        self.problems.append(f"<img srcset> {entry.strip()!r}: only files under {SCREENSHOTS} with a width, like \"/pictures/stonefold/a.jpg 1000w\"")
                    else:
                        self.pictures.append(parts[0])
            if tag == "img" and "alt" not in a:
                self.problems.append("<img> without alt")
            if tag == "img" and not (a.get("width") and a.get("height")):
                self.problems.append("<img> without width and height (the page would jump as it loads)")
            if tag == "source" and not a.get("media"):
                self.problems.append("<source> without media")
        elif tag == "a":
            if "href" not in a:
                self.problems.append("<a> without href")
            else:
                self.links.append((a["href"], a))
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(int(tag[1]))
            if tag == "h1":
                self.h1 += 1
        if tag in ("header", "main", "footer", "nav"):
            self.landmarks.add(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "script":
            self._in_script = False
        elif tag == "head":
            self._in_head = False

    def handle_data(self, data):
        if self._in_script:
            if data.strip():
                self.problems.append("a script written into the page")
            return
        if self._in_title:
            self.title += data
        if not self._in_head or self._in_title:
            self.words.append(data)

    def handle_comment(self, data):
        self.problems.append("an HTML comment (published pages carry none)")


def file_at(site, path):
    """The file an address stands for. Stonefold's own are in "site"; the rest of p3rk5.com is around it."""
    target = site.parent / path.lstrip("/")
    return target / "index.html" if path.endswith("/") else target


def resolves(site, href):
    return file_at(site, href.split("#", 1)[0].split("?", 1)[0]).is_file()


def check_words(text, a_page=True):
    problems = []
    flat = " ".join(text.replace("’", "'").split())
    if re.search(r"small flock", flat.replace(FLOCK_LINE, ""), re.IGNORECASE):
        problems.append(f"names the game: it is mentioned only by the line {FLOCK_LINE!r}")
    for pattern, why in NOT_YET:
        found = re.search(pattern, flat, re.IGNORECASE)
        if found:
            problems.append(f"says {found.group(0)!r}: {why}")
    # Pages only: the supplied artwork in docs/brand/ keeps its own title, and no page shows it.
    found = a_page and re.search(NO_COMPANY_NAME, flat, re.IGNORECASE)
    if found:
        problems.append(f"says {found.group(0)!r}: the site names no company (decision 73)")
    if a_page and "© 2026 p3rk5" not in flat:
        problems.append("the page doesn't carry the footer's '© 2026 p3rk5'")
    return problems


_IDS = {}


def ids_of(site, path):
    """The ids on a page of this site (by its address), for a link to a place in it."""
    target = file_at(site, path)
    key = str(target)
    if key not in _IDS:
        found = set()
        if target.is_file():
            page = Page()
            page.feed(target.read_text(encoding="utf-8"))
            found = page.ids
        _IDS[key] = found
    return _IDS[key]


def own_path(parts):
    """A page's address: stonefold/privacy/index.html is /stonefold/privacy/."""
    return HERE + "".join(part + "/" for part in parts[:-1])


def check_page(site, file):
    page = Page()
    raw = file.read_text(encoding="utf-8")
    page.feed(raw)
    page.close()
    problems = list(page.problems)

    if not raw.lower().startswith("<!doctype html>"):
        problems.append("doesn't start with <!doctype html>")
    if page.lang != "en":
        problems.append("<html lang=\"en\"> is missing")
    if page.csp != CSP:
        problems.append("the content-security rule is missing or changed")
    if page.referrer != "no-referrer":
        problems.append("<meta name=referrer content=no-referrer> is missing")
    if not page.viewport:
        problems.append("the viewport line is missing (the page won't fit a phone)")
    if not page.title.strip():
        problems.append("no <title>")
    if not page.description:
        problems.append("no description")
    parts = file.relative_to(site).parts
    # The guide is one long page, guide/index.html, and has the search. The theme key is on every page, once (THEME_KEY
    # above), and every page loads theme.js, so the theme chosen on one is worn on all.
    in_guide = parts[:1] == ("guide",)
    expected = GUIDE_SCRIPTS if in_guide else PAGE_SCRIPTS
    if page.script_srcs != expected:
        problems.append(f"scripts {page.script_srcs}; a page loads the theme script and the backdrop, in that order, then the guide's page its search")
    if page.buttons != 1:
        problems.append(f"{page.buttons} buttons; a page has the theme key, once, and no other button")
    if in_guide != ("guide-search" in page.ids):
        problems.append("the guide's page, and only it, holds the search box's place (id guide-search)")
    if page.refresh is not None:
        problems.append("no page here sends a reader on: that is the old site's to do")
    if page.canonical != ADDRESS + own_path(parts):
        problems.append(f"no <link rel=canonical href=\"{ADDRESS + own_path(parts)}\">: every page names its own address")
    if page.canonicals > 1:
        problems.append("more than one canonical link")
    if page.h1 != 1:
        problems.append(f"{page.h1} <h1> headings; a page has exactly one")
    for before, after in zip(page.headings, page.headings[1:]):
        if after > before + 1:
            problems.append(f"a heading jumps from h{before} to h{after}")
    for landmark in ("header", "nav", "main", "footer"):
        if landmark not in page.landmarks:
            problems.append(f"no <{landmark}>")

    for href, attrs in page.links:
        if href.startswith("mailto:"):
            if href not in SUPPORT:
                problems.append(f"{href}: not support's address with a subject that names Stonefold (mail_links)")
        elif href.startswith("#"):
            if href[1:] not in page.ids:
                problems.append(f"{href}: no such place on the page")
        elif href.startswith("/") and not href.startswith("//"):
            if not resolves(site, href):
                problems.append(f"{href}: the link goes nowhere")
            elif "#" in href and href.split("#", 1)[1] and href.split("#", 1)[1] not in ids_of(site, href.split("#", 1)[0]):
                problems.append(f"{href}: no such place on that page")
        elif href in OUTSIDE_LINKS:
            if "noreferrer" not in (attrs.get("rel") or ""):
                problems.append(f"{href}: an outside link needs rel=\"noreferrer\"")
        else:
            problems.append(f"{href}: not a page of this site, and not on the list of outside links")

    for file in page.pictures:
        screenshot = file.endswith(".jpg") and file.startswith(SCREENSHOTS)
        if not resolves(site, file) or not (file.endswith(".svg") or screenshot):
            problems.append(f"{file}: the picture is missing, or isn't an .svg of this site or a screenshot under {SCREENSHOTS}")

    problems += check_words(" ".join(page.words) + " " + (page.description or ""))
    return problems


def check_css(file):
    css = file.read_text(encoding="utf-8").replace(FONT_FACE, "", 1).replace(BLINK, "", 1).replace(PULSE, "", 1)
    problems = []
    for pattern, why in [
        (r"@import", "no imports"),
        (r"@font-face", "no web fonts"),
        (r"url\(", "nothing is loaded from a stylesheet"),
        (r"https?:|//[a-z]", "no addresses in the stylesheet"),
        (r"expression\(|behavior:", "no scripted styles"),
        (r"animation|transition|@keyframes", "no motion but the cursor's blink and the dot's pulse, as BLINK and PULSE have them"),
    ]:
        if re.search(pattern, re.sub(r"/\*.*?\*/", "", css, flags=re.S), re.IGNORECASE):
            problems.append(why)
    return problems


def check_js(site, file):
    name = "/" + str(file.relative_to(site.parent))
    if name == SEARCH_JS:
        return check_search_js(file)
    if name == SEARCH_INDEX_JS:
        return check_search_index(site, file)
    if name == BACKDROP_JS:
        return check_backdrop_js(file)
    if name == LOOK_JS:
        return check_look_js(file)
    if name != THEME_JS:
        return ["the only scripts are the theme key's, the backdrop, the guide's search and its index, and the one that keeps the look"]
    js = file.read_bytes()
    problems = []
    if hashlib.sha256(js).hexdigest() != THEME_JS_SHA256:
        problems.append("it changed. Read it, and if it is right, put its new SHA-256 in checks/stonefold.py")
    for pattern, why in [
        (rb"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.src\b|\.href\b|location|navigator|import|https?:", "it may not reach the network"),
        (rb"cookie|indexedDB|sessionStorage|caches", "it may keep nothing but the one word in localStorage"),
        (rb"eval|Function\(|innerHTML|createElement|document\.write|setTimeout|setInterval", "it may not make or run code"),
    ]:
        if re.search(pattern, js):
            problems.append(why)
    if set(re.findall(rb"localStorage\.\w+Item\(\s*\"([^\"]*)\"", js)) - {b"theme"}:
        problems.append("it may remember only \"theme\"")
    return problems


def check_backdrop_js(file):
    js = file.read_bytes()
    problems = []
    if hashlib.sha256(js).hexdigest() != BACKDROP_JS_SHA256:
        problems.append("it changed. Read it, and if it is right, put its new SHA-256 in checks/stonefold.py")
    for pattern, why in [
        (rb"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.src\b|\.href\b|location|navigator|import|https?:|toDataURL|toBlob", "it may not reach the network or hand its drawing on"),
        (rb"cookie|localStorage|sessionStorage|indexedDB|caches", "it may keep nothing"),
        (rb"eval|Function\(|innerHTML|outerHTML|insertAdjacentHTML|document\.write|setTimeout|setInterval", "it may not make or run code"),
    ]:
        if re.search(pattern, js):
            problems.append(why)
    made = re.findall(rb"createElement\(([^)]*)\)", js)
    if any(m != b'"canvas"' for m in made):
        problems.append("it may make only a canvas")
    if set(re.findall(rb"setAttribute\(\s*\"([^\"]*)\"", js)) - {b"aria-hidden"}:
        problems.append("it may set only aria-hidden, on its canvas")
    return problems


def check_look_js(file):
    js = file.read_bytes()
    problems = []
    if hashlib.sha256(js).hexdigest() != LOOK_JS_SHA256:
        problems.append("it changed. Read it, and if it is right, put its new SHA-256 in checks/stonefold.py")
    # It asks the browser two things: whether the reader has pressed or typed anything on this page yet, and which
    # address the page is at. (Only "pathname", which it reads and never sets.)
    js = js.replace(b"window.navigator.userActivation", b"").replace(b"window.location.pathname", b"")
    for pattern, why in [
        (rb"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.src\b|\.href\b|location|navigator|import|https?:", "it may not reach the network"),
        (rb"cookie|indexedDB|sessionStorage|caches", "it may keep nothing but the one word in localStorage"),
        (rb"eval|Function\(|innerHTML|outerHTML|insertAdjacentHTML|createElement|document\.write|setTimeout|setInterval", "it may not make or run code"),
    ]:
        if re.search(pattern, js):
            problems.append(why)
    if len(re.findall(rb"localStorage", js)) != len(re.findall(rb"localStorage\.(?:get|set)Item\(\"theme\"", js)):
        problems.append("it may remember only \"theme\"")
    if set(re.findall(rb"setAttribute\(\s*\"([^\"]*)\"", js)) - {b"data-theme"}:
        problems.append("it may set only the look")
    return problems


def check_search_js(file):
    js = file.read_bytes()
    problems = []
    if hashlib.sha256(js).hexdigest() != SEARCH_JS_SHA256:
        problems.append("it changed. Read it, and if it is right, put its new SHA-256 in checks/stonefold.py")
    for pattern, why in [
        (rb"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.src\b|\.href\b|location|navigator|import|https?:", "it may not reach the network"),
        (rb"cookie|localStorage|sessionStorage|indexedDB|caches", "it may keep nothing"),
        (rb"eval|Function\(|innerHTML|outerHTML|insertAdjacentHTML|document\.write|setTimeout|setInterval", "it may not make or run code"),
    ]:
        if re.search(pattern, js):
            problems.append(why)
    made = re.findall(rb"createElement\(([^)]*)\)", js)
    if any(m.strip(b'"') not in {b"input", b"p", b"ul", b"li", b"a", b"span", b"mark"} or not m.startswith(b'"') for m in made):
        problems.append("it may make only a box, a line, a list and its links")
    if set(re.findall(rb"setAttribute\(\s*\"([^\"]*)\"", js)) - {b"href", b"aria-label", b"autocomplete", b"spellcheck", b"role", b"aria-current"}:
        problems.append("it may set only an address on a link, the box's own labels and the mark on the list's current row")
    return problems


# The guide's search index, read with the same rules the builder uses: for each topic of the guide's one page, in its order, its place
# (/stonefold/guide/#section-topic), title (the topic's h3), section (the h2 of class sec before it) and the words under it (not a nav, a picture or a
# script). The builder is in the chat's scratchpad, not here, so this is its second reading: they must agree.
_VOID = {"br", "hr", "img", "input", "link", "meta", "source", "area", "base", "col", "embed", "param", "track", "wbr"}
_SKIP = {"nav", "svg", "script"}


class _Topics(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.skipping = [], 0
        self.group, self.in_group = "", False
        self.topics, self.cur, self.in_title = [], None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag in _VOID:
            return
        root = tag in _SKIP
        self.stack.append((tag, root, tag == "section" and "topic" in cls))
        if root:
            self.skipping += 1
        if tag == "h2" and "sec" in cls:
            self.group, self.in_group = "", True
        if tag == "section" and "topic" in cls:
            self.cur = {"id": a.get("id", ""), "g": "", "t": "", "x": []}
            self.topics.append(self.cur)
        if tag == "h3" and self.cur is not None and not self.cur["t"] and not self.in_title:
            self.in_title = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        while self.stack:
            t, root, is_topic = self.stack.pop()
            if root:
                self.skipping -= 1
            if is_topic:
                self.cur = None
            if t == "h2":
                self.in_group = False
            if t == "h3":
                self.in_title = False
            if t == tag:
                break

    def handle_data(self, data):
        if self.in_group and not self.skipping:
            self.group += data
        if self.cur is not None and not self.skipping:
            if not self.cur["g"]:
                self.cur["g"] = _words(self.group)
            if self.in_title:
                self.cur["t"] += data
            else:
                self.cur["x"].append(data)


def _plain(source):
    """The page as the words say it: the logo's <span class="wm"> around the name is only how it is set, and so is
    the colour a part's name wears (<span class="part-budget"> and the other three)."""
    source = source.replace('<span class="wm">Stonefold</span>', "Stonefold")
    return re.sub(r'<span class="part-(?:budget|calendar|reminders|notes)">([^<]*)</span>', r"\1", source)


def _words(text):
    return re.sub(r"\s+", " ", text).strip()


def guide_index_text(site):
    page = _Topics()
    page.feed(_plain((site / "guide" / "index.html").read_text(encoding="utf-8")))
    entries = [{"p": f"{HERE}guide/#{x['id']}", "t": _words(x["t"]), "g": x["g"], "x": _words(" ".join(x["x"]))} for x in page.topics]
    return "window.STONEFOLD_GUIDE=" + json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + ";\n"


def check_search_index(site, file):
    if not (site / "guide" / "index.html").is_file():
        return ["there is no guide to index"]
    if file.read_text(encoding="utf-8") != guide_index_text(site):
        return ["it is not what the guide's page says: run check.py --write-pages"]
    return []


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# The picture and its colour tag. Exif, text and dates (eXIf, tEXt, zTXt, iTXt, tIME) can hold the device, the
# software, dates and places, so anything not listed here is refused.
PNG_CHUNKS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"sRGB", b"gAMA", b"cHRM", b"tRNS"}


def png_problems(data):
    if data[:8] != PNG_SIGNATURE:
        return ["not a PNG"]
    i = 8
    seen_end = False
    while i + 12 <= len(data):
        length = int.from_bytes(data[i:i + 4], "big")
        kind = data[i + 4:i + 8]
        if kind not in PNG_CHUNKS:
            return [f"it carries a {kind.decode('latin-1')} chunk: strip it before publishing"]
        i += 12 + length
        if kind == b"IEND":
            seen_end = True
            break
    if not seen_end or i != len(data):
        return ["a damaged PNG, or something after its end"]
    return []


def check_png(file):
    return png_problems(file.read_bytes())


def check_ico(file):
    """An .ico of PNGs: its directory in order, every picture a clean PNG, nothing left over."""
    data = file.read_bytes()
    if data[:4] != b"\x00\x00\x01\x00":
        return ["not an .ico"]
    count = int.from_bytes(data[4:6], "little")
    end = 6 + 16 * count
    for n in range(count):
        entry = data[6 + 16 * n:22 + 16 * n]
        size = int.from_bytes(entry[8:12], "little")
        offset = int.from_bytes(entry[12:16], "little")
        if offset != end or offset + size > len(data):
            return ["a damaged .ico"]
        problems = png_problems(data[offset:offset + size])
        if problems:
            return problems
        end = offset + size
    if end != len(data):
        return ["something after the pictures in the .ico"]
    return []


def check_svg(file):
    return svg_problems(file.read_text(encoding="utf-8"))


def svg_problems(svg):
    problems = []
    if re.search(r"<script|<foreignObject|<image|<use|href=|\son\w+=|<style|<text|font|url\((?!#[a-z]+\))", svg, re.IGNORECASE):
        problems.append("the picture may hold only shapes (no scripts, links, styles, or words set in a font)")
    problems += check_words(re.sub(r"<[^>]+>", " ", svg), a_page=False)
    return problems


def check_font(site, file):
    """The one font: at its own path, a WOFF2, no bigger than a few kilobytes, exactly the pinned bytes."""
    if str(file.relative_to(site.parent)) != FONT_FILE:
        return [f"the only font file is {FONT_FILE}"]
    data = file.read_bytes()
    problems = []
    if data[:4] != b"wOF2":
        problems.append("not a WOFF2")
    if len(data) > 30000:
        problems.append("a font this big is not the heading font")
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        problems.append("it changed. Look at it, and if it is right, put its new SHA-256 in checks/stonefold.py")
    return problems


def check_jpg(file):
    """A picture of the app carries nothing but the picture and its colour profile.
    Exif and XMP (APP1) can hold the device, the software, dates and places; comments can hold anything."""
    data = file.read_bytes()
    if data[:2] != b"\xff\xd8":
        return ["not a JPEG"]
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return ["a damaged JPEG"]
        marker = data[i + 1]
        if marker == 0xDA:
            return []
        if marker in (0xE1, 0xFE):
            return ["it carries Exif, XMP or a comment: strip it before publishing"]
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    return ["a damaged JPEG"]


# What the front page and Stonefold's own address say of it. Both are written in index.html at the top of this repo, but
# for the lines in the head of stonefold/index.html from its title to its canonical link (see check.py).
OWN_LINES = re.compile(r'<title>.*?<link rel="canonical"[^>]*>', re.S)


def check_home(site, file):
    """Stonefold's own address: this app the first place after the list, its headline the one h1, and no claim in its
    section or its head lines that the rules refuse. (check.py sees to it that the page is the front page's.)"""
    raw, problems = file.read_text(encoding="utf-8"), []
    own = OWN_LINES.search(raw)
    if not own:
        return ["it has no title, or no canonical link after it"]
    head = Page()
    head.feed("<head>" + own.group(0))
    problems += head.problems
    if set(re.findall(r"<(\w+)", own.group(0))) - {"title", "meta", "link"} or len(re.findall("<link", own.group(0))) != 1:
        problems.append("its own lines hold a title, meta lines and the canonical link, and nothing else")
    if not head.title.strip() or not head.description:
        problems.append("no <title>, or no description")
    if head.canonical != ADDRESS + HERE or f'property="og:url" content="{ADDRESS}{HERE}"' not in own.group(0):
        problems.append(f"its canonical link and its og:url are {ADDRESS}{HERE}")
    if head.refresh is not None or "robots" in own.group(0):
        problems.append("search may list it, and it sends nobody elsewhere")
    section = re.search(r'<div id="shelf">\s*<section class="entry place wide" id="stonefold" data-place>(.*?)</section>', raw, re.S)
    if not section or '<div id="intro">' not in raw:
        return problems + ["the front page's first lines aren't on show, or Stonefold isn't the first place after them"]
    if len(re.findall(r"<h1\b", raw)) != 1 or "<h1>" not in section.group(1):
        problems.append("the one <h1> is Stonefold's headline")
    problems += [f"Stonefold's section has no link to {path}" for path in (HERE + "guide/", HERE + "privacy/", HERE + "support/") if f'href="{path}"' not in section.group(1)]
    page = Page()
    page.feed(section.group(1))
    content = " ".join(re.findall(r'content="([^"]*)"', own.group(0)))
    words = " ".join([head.title, content, *page.words])
    problems += check_words(words, a_page=False)
    found = re.search(NO_COMPANY_NAME, words)
    if found:
        problems.append(f"says {found.group(0)!r}: the site names no company (decision 73)")
    return problems


def check_site(site):
    """Everything in Stonefold's folder, the scripts its pages share with the other apps', and its pictures."""
    failures = {}
    files = sorted(p for p in site.rglob("*") if p.is_file() and p.name != ".DS_Store")
    shared = [file_at(site, name) for name in (THEME_JS, BACKDROP_JS, LOOK_JS)]
    pictures = sorted(p for p in (site.parent / SCREENSHOTS.strip("/")).glob("*") if p.is_file() and p.name != ".DS_Store")
    for file in files + shared + pictures:
        name = str(file.relative_to(site.parent))
        if not file.is_file():
            problems = ["it is missing"]
        elif file in pictures:
            problems = check_jpg(file) if file.suffix == ".jpg" else ["only a .jpg is kept with the pictures"]
        elif file.suffix not in ALLOWED_FILES:
            problems = ["this kind of file is not published here"]
        elif file.suffix == ".html":
            problems = check_home(site, file) if file == site / "index.html" else check_page(site, file)
        elif file.suffix == ".css":
            problems = check_css(file)
        elif file.suffix == ".svg":
            problems = check_svg(file)
        elif file.suffix == ".js":
            problems = check_js(site, file)
        elif file.suffix == ".png":
            problems = check_png(file)
        elif file.suffix == ".ico":
            problems = check_ico(file)
        else:
            problems = check_font(site, file)
        if problems:
            failures[name] = problems
    return failures


GOOD_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="referrer" content="no-referrer">
<title>T</title><meta name="description" content="D">
<link rel="canonical" href="https://p3rk5.com/stonefold/{at}/"><link rel="stylesheet" href="/stonefold/styles.css"><script src="/pages/theme.js"></script><script src="/pages/backdrop.js"></script>{head}</head>
<body><header><nav><a href="/">Home</a></nav><button type="button" id="theme-toggle" aria-label="Switch theme" hidden></button></header>
<main>{body}</main><footer>© 2026 p3rk5</footer>{scripts}</body></html>
"""
KEY_TAG = '<button type="button" id="theme-toggle" aria-label="Switch theme" hidden></button>'
SEARCH_TAGS = f'<script src="{SEARCH_INDEX_JS}"></script><script src="{SEARCH_JS}"></script>'
GUIDE_BODY = ('<nav aria-label="Guide"><a href="/stonefold/guide/#a-b">B</a></nav><div id="guide-search" hidden></div><h1>Guide</h1>'
              '<h2 class="sec" id="a">A</h2><section class="topic" id="a-b"><h3>B</h3><p>Some words here.</p></section>')


def good(body="", head="", csp=CSP):
    return GOOD_PAGE.format(csp=csp, at="support", head=head, body="<h1>One</h1>" + body, scripts="")


def guide(body=GUIDE_BODY, scripts=SEARCH_TAGS):
    return GOOD_PAGE.format(csp=CSP, at="guide", head="", body=body, scripts=scripts)


BAD = [
    ("a script", "body", "<script>1</script>"),
    ("a second copy of the switch's script", "body", '<script src="/pages/theme.js"></script>'),
    ("the switch's script, deferred to another file", "head", '<script src="/pages/theme.js" integrity="x"></script>'),
    ("another button", "body", '<button type="button">Buy</button>'),
    ("the old picker's button for a theme", "body", '<button type="button" data-look="frost"></button>'),
    ("a second theme key", "body", '<button type="button" id="theme-toggle" aria-label="Switch theme" hidden></button>'),
    ("a script from elsewhere", "head", '<script src="https://example.com/a.js"></script>'),
    ("an event handler", "body", '<p onclick="x()">hi</p>'),
    ("an inline style", "body", '<p style="color:red">hi</p>'),
    ("a picture from elsewhere", "body", '<img src="https://example.com/p.gif" alt="" width="1" height="1">'),
    ("a picture that isn't there", "body", '<img src="/nope.svg" alt="" width="1" height="1">'),
    ("a picture with no alt", "body", '<img src="/stonefold/mark.svg" width="1" height="1">'),
    ("a picture list", "body", '<img src="/stonefold/mark.svg" srcset="/stonefold/mark.svg 1x, https://example.com/p.gif 2x" alt="" width="1" height="1">'),
    ("a source from elsewhere", "body", '<picture><source srcset="https://example.com/p.svg" media="(min-width: 1px)"></picture>'),
    ("a web font", "head", '<link rel="stylesheet" href="https://fonts.example.com/f.css">'),
    ("a preconnect", "head", '<link rel="preconnect" href="/x">'),
    ("a manifest", "head", '<link rel="manifest" href="/stonefold/mark.svg">'),
    ("an icon from elsewhere", "head", '<link rel="apple-touch-icon" href="https://example.com/i.png">'),
    ("an icon that isn't there", "head", '<link rel="apple-touch-icon" href="/nope.png">'),
    ("a form", "body", "<form></form>"),
    ("an iframe", "body", "<iframe></iframe>"),
    ("a link to the old site", "body", '<a href="https://stonefoldapp.com/">x</a>'),
    ("the look's script on another page", "head", '<script src="/look.js"></script>'),
    ("the search on a page outside the guide", "head", '<script src="/stonefold/guide/search-index.js"></script><script src="/stonefold/guide/search.js"></script>'),
    ("a refresh", "head", '<meta http-equiv="refresh" content="0;url=https://example.com">'),
    ("a dead link", "body", '<a href="/nowhere/">x</a>'),
    ("an unlisted outside link", "body", '<a href="https://example.com/">x</a>'),
    ("another address", "body", '<a href="mailto:someone@example.com">x</a>'),
    ("a mail that doesn't say which app", "body", '<a href="mailto:support@p3rk5.com">x</a>'),
    ("a mail that names another app", "body", '<a href="mailto:support@p3rk5.com?subject=Support%20%E2%80%93%20Time%20to%20Sip">x</a>'),
    ("a mail whose subject is cut at the name's &", "body",
     '<a href="mailto:support@p3rk5.com?subject=Support%20%E2%80%93%20Stonefold%3A%20Budget%20&amp;%20Planner">x</a>'),
    ("a mail with words written for the reader", "body",
     '<a href="mailto:support@p3rk5.com?subject=Support%20%E2%80%93%20Stonefold%3A%20Budget%20%26%20Planner&amp;body=x">x</a>'),
    ("a skipped heading", "body", "<h3>x</h3>"),
    ("a second h1", "body", "<h1>x</h1>"),
    ("a comment", "body", "<!-- note -->"),
    ("never leaves", "body", "<p>Your data never leaves your device.</p>"),
    ("military-grade", "body", "<p>Military-grade encryption.</p>"),
    ("the label", "body", "<p>Data Not Collected.</p>"),
    ("download", "body", "<p>Download it today.</p>"),
    ("the store", "body", "<p>Soon on the App Store.</p>"),
    ("a price", "body", "<p>$9.99 once.</p>"),
    ("a price that only starts like the owner's", "body", "<p>$29.995 once.</p>"),
    ("the owner's price in euros", "body", "<p>€29.99 once.</p>"),
    ("the old price", "body", "<p>$24.99 once.</p>"),
    ("a working title", "body", "<p>Teasel Notes</p>"),
    ("recovery", "body", "<p>We can recover your passphrase.</p>"),
    ("recovering, beside the sheet", "body", "<p>Print the recovery sheet. We can do the recovery for you.</p>"),
    ("only you", "body", "<p>Only you can open it.</p>"),
    ("hardware", "body", "<p>The Secure Enclave guards the key.</p>"),
    ("sharing", "body", "<p>Sharing is by invitation.</p>"),
    ("sharing, beside Apple's name", "body", "<p>Family Sharing is Apple's. Sharing is ours.</p>"),
    ("a family sharing of our own", "body", "<p>Our family sharing is easy.</p>"),
    ("a model", "body", "<p>It runs on iPhone 11 and later.</p>"),
    ("a retired name", "body", "<p>Bellwether Budget</p>"),
    ("the game by name", "body", "<p>Small Flock is a herding game.</p>"),
    ("the game's line, reworded", "body", "<p>There is a small flock of sheep in here.</p>"),
]


def self_test():
    """Plants one fault at a time in a small copy of these pages, and says which slip through."""
    missed, planted = [], 0
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        site = root / "stonefold"
        plain = {
            "index.html": b"<!doctype html><title>front</title>",      # the front page: only that it is there matters
            "look.js": (ROOT / "look.js").read_bytes(),
            "pages/theme.js": (ROOT / "pages/theme.js").read_bytes(),
            "pages/backdrop.js": (ROOT / "pages/backdrop.js").read_bytes(),
            "stonefold/styles.css": (FONT_FACE + "\n" + BLINK + "\n" + PULSE + "\nbody { margin: 0 }\n").encode(),
            "stonefold/mark.svg": b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>\n',
            FONT_FILE: (ROOT / FONT_FILE).read_bytes(),
            "stonefold/support/index.html": good().encode(),
            "stonefold/guide/index.html": guide().encode(),
            "stonefold/guide/search.js": (SITE / "guide/search.js").read_bytes(),
        }

        def put(name, data):
            _IDS.clear()
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))

        for name, data in plain.items():
            put(name, data)
        put("stonefold/guide/search-index.js", guide_index_text(site))
        plain["stonefold/guide/search-index.js"] = (root / "stonefold/guide/search-index.js").read_bytes()

        def passes(what, name, data):
            """True if this is let through, as it should be."""
            put(name, data)
            told = check_site(site)
            put(name, plain[name]) if name in plain else (root / name).unlink()
            if told:
                print(f"self-test: {what} was refused:", told)
            return not told

        def plant(what, name, data):
            nonlocal planted
            planted += 1
            put(name, data)
            if not check_site(site):
                missed.append(what)
            put(name, plain[name]) if name in plain else (root / name).unlink()

        def chunk(kind, body=b""):
            return len(body).to_bytes(4, "big") + kind + body + b"\x00\x00\x00\x00"

        def ico_of(png):
            return b"\x00\x00\x01\x00\x01\x00" + b"\x10\x10\x00\x00\x01\x00\x20\x00" + len(png).to_bytes(4, "little") + (22).to_bytes(4, "little") + png

        clean_jpg = b"\xff\xd8\xff\xe0\x00\x04JF\xff\xda\x00\x02\xff\xd9"
        exif_jpg = b"\xff\xd8\xff\xe1\x00\x08Exif\x00\x00\xff\xda\x00\x02\xff\xd9"
        head, tail = PNG_SIGNATURE + chunk(b"IHDR", b"\x00" * 13), chunk(b"IDAT", b"x") + chunk(b"IEND")
        clean_png, exif_png, text_png = head + chunk(b"sRGB", b"\x00") + tail, head + chunk(b"eXIf", b"MM") + tail, head + chunk(b"tEXt", b"a\x00b") + tail
        support, look = "stonefold/support/index.html", plain["look.js"]
        allowed = ("<p>The recovery sheet is a page you print. It costs $29.99, paid once.</p><p>Sync is end-to-end encrypted, through your own iCloud.</p>"
                   f"<p>Apple's Family Sharing, with Purchase Sharing on.</p><p>{FLOCK_LINE}</p>")
        if not all([passes("the small site", support, good()),
                    passes("a page with the mark", support, good('<img src="/stonefold/mark.svg" alt="" width="1" height="1">')),
                    passes("the recovery sheet, the owner's price or the game's line", support, good(allowed)),
                    passes("a clean PNG", "stonefold/icon.png", clean_png), passes("a clean .ico", "stonefold/favicon.ico", ico_of(clean_png)),
                    passes("a clean picture", "pictures/stonefold/1.jpg", clean_jpg)]):
            return 1

        for what, where, snippet in BAD:
            plant(what, support, good(**{where: snippet}))
        for what, html in [
            ("a page that names the company", good().replace("© 2026 p3rk5", f"© 2026 p3rk5 {OLD_COMPANY} LLC")),
            ("a loosened content-security rule", good(csp="default-src *")),
            ("a page without the theme key", good().replace(KEY_TAG, "")),
            ("a theme key that shows before its script runs", good().replace(" hidden", "")),
            ("a page without the backdrop", good().replace('<script src="/pages/backdrop.js"></script>', "")),
            ("a page without its canonical link", good().replace('<link rel="canonical" href="https://p3rk5.com/stonefold/support/">', "")),
            ("a canonical link to the old site", good().replace("https://p3rk5.com/stonefold/", "https://stonefoldapp.com/")),
            ("a canonical link to another page", good().replace("/stonefold/support/", "/stonefold/guide/")),
            ("two canonical links", good(head='<link rel="canonical" href="https://p3rk5.com/stonefold/support/">')),
        ]:
            plant(what, support, html)
        for what, css in [
            ("a css import", '@import "x.css";'), ("a css font", "@font-face { }"),
            ("a css url", "body { background: url(https://example.com/x.png) }"),
            ("another animation beside the blink", BLINK + "\n.dot { animation: blink 1s infinite }"),
            ("a faster blink", BLINK.replace("1.1s", "0.2s")), ("a faster pulse", PULSE.replace("2.4s", "0.2s")),
            ("a pulse that ignores less motion", PULSE.split("\n\n@media")[0]),
            ("another animation beside the pulse", PULSE + "\n.mark { animation: pulse 1s infinite }"),
            ("a transition", "a { transition: color 1s }"),
            ("a second @font-face", FONT_FACE + '\n@font-face { font-family: x; src: url("/stonefold/fonts/other.woff2") }\n'),
        ]:
            plant(what, "stonefold/styles.css", css)
        for what, svg in [
            ("words in a picture", '<text font-family="Avenir Next">HI</text>'), ("a script in a picture", "<script>1</script>"),
            ("a picture that reaches out for its colour", '<rect width="1" height="1" fill="url(https://example.com/a.svg#b)"/>'),
            ("a picture that takes its colour from another file", '<rect width="1" height="1" fill="url(/mark.svg#b)"/>'),
        ]:
            plant(what, "stonefold/mark.svg", f'<svg xmlns="http://www.w3.org/2000/svg">{svg}</svg>')
        for what, name, data in [
            ("a changed theme.js", "pages/theme.js", plain["pages/theme.js"] + b'\nfetch("/log");\n'),
            ("a changed backdrop.js", "pages/backdrop.js", plain["pages/backdrop.js"] + b"\n"),
            ("a changed look.js", "look.js", look + b"\n"),
            ("a changed search.js", "stonefold/guide/search.js", plain["stonefold/guide/search.js"] + b'\nfetch("/log");\n'),
            ("a search index that says what the page doesn't", "stonefold/guide/search-index.js", plain["stonefold/guide/search-index.js"].replace(b"Some words here.", b"Some other words.")),
            ("a .js file", "stonefold/tracker.js", b"1"), ("an .xml file", "stonefold/feed.xml", b"<rss/>"),
            ("a picture with Exif", "pictures/stonefold/1.jpg", exif_jpg), ("a .jpg outside the pictures' folder", "stonefold/1.jpg", clean_jpg),
            ("a PNG with Exif", "stonefold/icon.png", exif_png), ("a PNG with text", "stonefold/icon.png", text_png),
            ("a PNG with a tail", "stonefold/icon.png", clean_png + b"x"), ("a fake PNG", "stonefold/icon.png", b"not a picture"),
            ("an .ico holding a PNG with Exif", "stonefold/favicon.ico", ico_of(exif_png)), ("an .ico with a tail", "stonefold/favicon.ico", ico_of(clean_png) + b"x"),
            ("a changed font file", FONT_FILE, plain[FONT_FILE] + b"x"), ("a font that is not a WOFF2", FONT_FILE, b"not a font"),
            ("a font file in another place", "stonefold/fonts/other.woff2", plain[FONT_FILE]),
            ("the guide without its search", "stonefold/guide/index.html", guide(scripts="")),
            ("the guide without the search box's place", "stonefold/guide/index.html", guide(GUIDE_BODY.replace('id="guide-search" ', ""))),
            ("a link to a place that is not on the page", "stonefold/guide/index.html", guide(GUIDE_BODY.replace("words here", 'words <a href="/stonefold/guide/#nope">here</a>'))),
        ]:
            plant(what, name, data)
        # Each of these is caught by its own rule, not only because the file no longer matches its pin.
        for name, check, more in [
            ("look.js", check_look_js, [b'fetch("/log");', b"window.navigator.sendBeacon;", b'localStorage.setItem("seen", "1");', b'document.createElement("img");', b'window.location.href = "/";']),
            ("pages/backdrop.js", check_backdrop_js, [b'fetch("/log");', b'localStorage.setItem("seen", "1");', b'document.createElement("img");']),
        ]:
            for line in more:
                planted += 1
                put(name, plain[name] + b"\n" + line + b"\n")
                if len(check(root / name)) < 2:
                    missed.append(f"{name} with {line.decode()}")
            put(name, plain[name])

        # Stonefold's own address: the real page passes, and each of these changes to it is caught.
        real, page = (SITE / "index.html").read_text(encoding="utf-8"), site / "index.html"
        page.write_text(real, encoding="utf-8")
        if check_home(site, page):
            print("self-test: Stonefold's own address was refused:", check_home(site, page))
            return 1
        for what, old, new in [
            ("kept out of search", '<link rel="canonical"', '<meta name="robots" content="noindex">\n<link rel="canonical"'),
            ("a script among its own lines", '<link rel="canonical"', '<script src="/pages/theme.js"></script><link rel="canonical"'),
            ("sends readers elsewhere", '<link rel="canonical"', '<meta http-equiv="refresh" content="0; url=/"><link rel="canonical"'),
            ("the old site's canonical link", f'rel="canonical" href="{ADDRESS}{HERE}"', 'rel="canonical" href="https://stonefoldapp.com/"'),
            ("no description", '<meta name="description"', '<meta name="note"'),
            ("a description that names the company", '<meta name="description" content="', f'<meta name="description" content="{OLD_COMPANY}. '),
            ("hides the front page's first lines", '<div id="intro">', '<div id="intro" hidden>'),
            ("a second h1", '<h2 class="headline"', '<h1 class="headline"'),
            ("a headline that is no h1", "<h1>", "<h2>"),
            ("no Support key", 'href="/stonefold/support/"', 'href="/stonefold/guide/"'),
            ("promises what the rules forbid", "with a reminder to pay.</p>", "with a reminder to pay. Your data never leaves your device.</p>"),
        ]:
            planted += 1
            page.write_text(real.replace(old, new, 1), encoding="utf-8")
            if old not in real or not check_home(site, page):
                missed.append("Stonefold's own address: " + what)
        page.unlink()

    if missed:
        print("self-test: these slipped through:", ", ".join(missed))
        return 1
    print(f"self-test: all {planted} planted faults were caught")
    return 0


def main():
    if "--self-test" in sys.argv:
        return self_test()
    failures = check_site(SITE)
    for name, problems in failures.items():
        for problem in problems:
            print(f"{name}: {problem}")
    if failures:
        print(f"\nNot clean: {sum(len(p) for p in failures.values())} problem(s).")
        return 1
    print(f"clean: {len(list(SITE.rglob('*.html')))} pages checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
