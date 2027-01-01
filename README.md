# p3rk5.com

The source of [p3rk5.com](https://p3rk5.com) and of its apps' pages. Plain files, no build step.

| Address | What it is |
| --- | --- |
| `/` | the front page |
| `/stonefold/`, `/stonefoldmail/`, `/otto/`, `/thebooksikeep/`, `/timetosip/` | the same page, with that app already printed below the list |
| `/stonefold/guide/` | Stonefold's guide |
| `/stonefold/`, `/thebooksikeep/` and `/timetosip/`, each with `privacy/` and `support/` | those apps' privacy and support pages |
| `/koi/` | a calm koi pond on a page of its own; nothing links to it |

Until 2026-12-30 Stonefold, The Books I Keep and Time to Sip had sites of their own, stonefoldapp.com, thebooksikeep.com and timetosip.com. Those addresses now only lead here, each from a small repository of its own. They have to stay: Stonefold's app and its page in the App Store link to them.

## The front page

- `index.html`, `styles.css`, `script.js` and the short `look.js` are the whole page. The logo is drawn inside `index.html` and takes its colours from `styles.css`.
- The page is one terminal. Each place (`stonefold`, `mail`, `otto`, `books`, `sip`, `house`, `contact`, `privacy`) is a section in `index.html` that is printed under the prompt when its name is typed or tapped. With scripts off, every section shows, in order. To add a place, follow the note at the top of `<main>` in `index.html`.
- Six of the places are apps: Stonefold: Budget & Planner (`stonefold`), Stonefold: Mail (`mail`), Otto, The Books I Keep (`books`), Time to Sip (`sip`), and See It Built First (`house`). The last runs in a browser and is in development, so it has no address here yet: `/seeitbuiltfirst/` is kept for the app itself. Each has a colour of its own in `styles.css`, worn by its name in the list and by the dot and links in its section. Their icons are drawn once inside `index.html`, from the apps' own drawings. An app's full name can be typed too, and `code` opens Otto, where its source is (see `ALSO` in `script.js`).
- Stonefold, The Books I Keep and Time to Sip have a whole section each: a headline, a few words, keys to the app's own pages, and pictures in both looks with their keys (`pictures/`). Stonefold's look is the block "Stonefold's Home" in `styles.css`, the other two's is the block after it. An `<img>` there has `loading` and `sizes` ahead of `srcset` on purpose: the other way round, printing the section fetched all 32 pictures instead of one.
- There is no menu and no row of keys. A place is opened from the list or by its name; `theme`, `clear`, `koi` and `home` are typed, or tapped in what `help` prints. The apps' other pages do have a row of keys, which is their way about.
- Three koi swim behind the page, drawn by `script.js` on a layer of their own. Typing `koi` sends them off and calls them back, and a tap on empty screen feeds them. For anyone who asks for less motion they stay away unless asked for, and then hold still. On a visit that begins at `/stonefold/` they also stay away until `koi` is typed.
- Typing `ice` or `lily` in the light look lays one of two things on the pond, drawn by `script.js` on a layer of its own over the koi: thin ice that grows in from the window's edges, under which a koi is a shadow and which a tap cracks, or lily pads and blossoms that drift, hide the koi under them and are nudged by the ripple a tap sends out. One at a time, the same every time. Typed again, or after `home`, it goes. They are for the light look only: typed in the dark one they turn the page light first, and they step out whenever the page is dark. For anyone who asks for less motion they hold still.

## An address for each app

- Choosing an app changes the address and the tab's title in place: nothing is loaded, nothing moves, and Back still leaves the page, as if there were one address. `APPS` in `script.js` has each app's address and title, and `APPS` in `check.py` has the same list. After a choice, Reload shows what was chosen from its first line.
- `stonefold/index.html` and the other four are **made from `index.html`** and never edited, but for the lines in the head from `<title>` to the canonical link: those say what the page is to a search engine and in a link preview, and are written there. After any change to `index.html`, run `python3 check.py --write-pages`. It writes the five pages, `sitemap.xml` and the words of the guide's search again.
- So every address in `index.html`, `styles.css` and `script.js` starts with a `/`.
- Older links still work: `/#stonefold`, `/stonefold/#price`, and a link to one picture (`/stonefold/#picture-mac-3`).
- The three apps with pages of their own remember the light or dark look, as one word in the browser (`look.js` on the page itself, `pages/theme.js` on their other pages). The front page, Mail and Otto keep nothing. `look.js` must stay after the stylesheet in the head: ahead of it, Safari sometimes drew an empty page for an instant.
- To add an app: its section and its row in `index.html`, its line in `APPS` in both files, and a folder with an `index.html` that holds only the lines from `<title>` to the canonical link; then `--write-pages`.

## The apps' other pages

- `pages/` is what they share: `frame.css` (the column, the first line, the footer, the row of keys, both looks), `backdrop.js` (the moving dots) and `theme.js` (the `theme` key). `front.css` is p3rk5's own colour, for `404.html`.
- `stonefold/styles.css`, `thebooksikeep/site.css` and `timetosip/site.css` are each app's own look. Stonefold's pages use its own stylesheet alone, with one small font.
- The guide's search is `stonefold/guide/search.js`. The words it reads are in `search-index.js`, made from the guide: after changing the guide, run `python3 check.py --write-pages`, which writes it again.
- The privacy and support pages describe the apps. When an app changes what it stores, sends or asks for, change its page first, with the date at the top.
- What may be said about Stonefold, and how its pages are written, is in `CLAUDE.md`.
- Each app's folder has its own icons and its own `og.png`, the picture shown when its address is shared. Mail and Otto wear p3rk5's.

## Apple's App Store button

Apple's badge was in Stonefold's section for about an hour on 2026-12-29, and is off until version 1.0.1 of the app is out. Putting it back is now one change in this repository, on the owner's word. The commit "The App Store button comes off until 1.0.1 is out" (9fff771) took it off. The page has changed since, so put its lines back by hand rather than reverting it:

1. `git checkout 9fff771^ -- app-store-badge.svg`
2. In `index.html`, the badge's link ahead of the Guide button, with `src="/app-store-badge.svg"`, and the line of trademarks under the pictures; in `styles.css`, the rules for `.store` and `.credit`. `git show 9fff771` has them all.
3. On `stonefold/guide/`, `stonefold/privacy/` and `stonefold/support/`, Apple's banner after the viewport line: `<meta name="apple-itunes-app" content="app-id=6840405495">`.
4. In `checks/stonefold.py`, the rule "no page names or links the store until 1.0.1 is out". The rules for the badge that stood in its place are in stonefoldapp.com's repository, commit 77f072b, `scripts/check.py`.
5. `python3 check.py --write-pages`, then `python3 check.py`.

## Before publishing, and after

```
python3 check.py
```

It looks for anything loaded from another site, anything kept in the browser that shouldn't be, leftover test code, links and pictures that lead nowhere, a page at an app's address that isn't `index.html`, colours that don't match or can't be read, and what each app's pages must and must not say. After publishing, `python3 check.py --live` also checks that p3rk5.com is serving these files. `python3 checks/stonefold.py --self-test` plants a fault for each of Stonefold's rules and sees that it is caught.

To look at the site on your own machine, run this and open http://localhost:4173:

```
python3 -m http.server 4173
```

`CNAME` tells GitHub Pages the site's address, and `.nojekyll` to serve the files as they are. `404.html` is shown for an address that doesn't exist.

No page sets a cookie, runs analytics or loads anything from another site, and each one's Content-Security-Policy refuses anything that is not one of the site's own files. The only thing ever kept in a browser is the look a reader chose, as one word, on the pages of the three apps that remember it.
