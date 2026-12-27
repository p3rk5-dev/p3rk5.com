# p3rk5.com

The source of [p3rk5.com](https://p3rk5.com): one page, no build step.

- `index.html`, `styles.css`, `script.js` and the short `early.js` are the whole page. The logo is drawn inside `index.html` and takes its colours from `styles.css`.
- The page is one terminal. Each place (`stonefold`, `otto`, `books`, `sip`, `privacy`) is a section in `index.html` that is printed under the prompt when its name is typed or tapped. With scripts off, every section shows, in order. To add a place, follow the note at the top of `<main>` in `index.html`.
- Four of the places are apps: Stonefold, Otto, The Books I Keep (`books`) and Time to Sip (`sip`). Each has a colour of its own in `styles.css`, worn by its name in the list and by the dot and links in its section. Their icons are drawn once inside `index.html`, from the apps' own drawings. In the list, an app's name opens its section here and its logo goes to the app's own site, or to its section until that site is live. An app's full name can be typed too, and `code` opens Otto, where its source is (see `ALSO` in `script.js`).
- Stonefold's section is the Home of its own site, [stonefoldapp.com](https://stonefoldapp.com), shown in place: the headline, the price, both paragraphs, the Guide button, and the pictures with their keys, in both looks. It is that page's own markup, set down letter for letter in `index.html` (don't edit it by hand), and the pictures are copies in `pictures/stonefold/`. Its look is the block "Stonefold's Home" in `styles.css`, which carries that site's own sizes and colours, and `script.js` works its picture keys. When Stonefold's Home changes, publish that site first, then bring this copy up to date: `python3 check.py --stonefold` prints the section as it should be, and the pictures are copied from that site's `pictures/` folder. If its look changed too, change the block in `styles.css` and compare the two pages side by side.
- Choosing Stonefold really goes to stonefoldapp.com, while the page looks as if nothing happened, and choosing anything else there comes back the same way (see "Crossing" in `script.js`). stonefoldapp.com serves a copy of this page at `/p3rk5/` for that. All the page shows is packed in the link after the `#`, which browsers don't send to a server. Anyone can write such a link, so it holds only command words and lines the script knows, and numbers, each checked; anything else is thrown away whole, and an entry made of a visitor's own words reads "…" on the other side.
  - **To turn it off:** `const CROSS = true;` becomes `false` in `script.js`. Stonefold then shows in place, on p3rk5.com, as it did before.
  - **Reload** on p3rk5.com shows the place in the address, as always; on stonefoldapp.com it shows that site's own Home. **Back** leaves the page, as it did when there was one address: a crossing takes the last one's place in the browser's history and adds no step. With no network, everything shows in place. A command given, or one begun, while the other site is still loading goes along; if it belongs on the first site after all, that page is loaded again with both.
  - **The copy** is made from the files here and never edited there: `python3 check.py --write-copy <that site's docs folder>` writes it, with the few changes listed in `copy_there` in `check.py`. After any change to the page, write the copy again, pin it in that repo's `scripts/check.py`, publish that site first and this one second.
  - `early.js` must stay after the stylesheet in the head. Ahead of it, Safari sometimes drew an empty page for an instant.
- Three koi swim behind the page, drawn by `script.js` on a layer of their own. Typing `koi` sends them off and calls them back, and a tap on empty screen feeds them. For anyone who asks for less motion they stay away unless asked for, and then hold still.
- Typing `ice` or `lily` in the light look lays one of two things on the pond, drawn by `script.js` on a layer of its own over the koi: thin ice that grows in from the window's edges, under which a koi is a shadow and which a tap cracks, or lily pads and blossoms that drift, hide the koi under them and are nudged by the ripple a tap sends out. One at a time, the same every time. Typed again, or after `home`, it goes. They are for the light look only: typed in the dark one they turn the page light first, and they step out whenever the page is dark. For anyone who asks for less motion they hold still.
- `favicon.svg`, `favicon-32.png` and `apple-touch-icon.png` are the site's icon. `og.png` is the picture shown when the address is shared.
- `koi/index.html` is a separate calm koi pond page at p3rk5.com/koi/, one self-contained file. It keeps the screen awake while it is open, with the Screen Wake Lock and a tiny silent video. Nothing on the main page links to it.
- `CNAME` tells GitHub Pages the site's address. `.nojekyll` tells it to serve the files as they are.

The page sets no cookies, runs no analytics, stores nothing in the browser and loads nothing from other sites.
Its Content-Security-Policy refuses anything that is not one of its own files.

To look at it on your own machine:

```
python3 -m http.server 4173
```

Then open http://localhost:4173.

Before publishing, run `python3 check.py`. It looks for script errors, anything loaded from another site, anything kept in the browser, leftover test code, light colours that don't match, and places that aren't wired up. It also reads stonefoldapp.com and fails if Stonefold's section here differs from that site's Home in its words or in any picture file, so it needs the network. And it fails if the copy of this page on stonefoldapp.com is not this page: `python3 check.py --there <docs folder>` compares with a folder instead, before that site is published. After publishing, `python3 check.py --live` also checks that p3rk5.com is serving these files.
