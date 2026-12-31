# CLAUDE.md: rules for p3rk5.com and its apps' pages

Read `README.md` first: it says what is where. This file is what must stay true. The dated story behind Stonefold's rules, with the owner's own words, is in the repository of stonefoldapp.com, `CLAUDE.md` and `README.md`; where a line there says how that site was built, the shape here holds, and where it says what may be claimed about Stonefold, it still holds.

## Every page

- **Pushing `main` publishes.** Each push waits for the owner's own yes, for that push. No force push, and no rewritten history.
- **Nothing that could track a reader.** No analytics, cookies, forms, embeds, or files from another site. Each page's Content-Security-Policy stays as strict as it is. The one thing ever kept in a browser is the look, one word, on the pages of the three apps that remember it.
- **No link ever breaks.** An address that has worked keeps working. Stonefold's app opens `https://stonefoldapp.com` and its `/privacy/`, and its App Store page links to the privacy and support pages there: those lead to `/stonefold/` and the pages under it, so a page here that an old address leads to is never moved or taken away without the forwarding page changed first.
- **Names.** The site is p3rk5's. The owner is "the owner" in this repository, in commit messages and on every page, never a name. The companies that once stood behind the apps are named nowhere. Commits are by `p3rk5`.
- **Mail.** The front page shows `hello@p3rk5.com`; every app's own pages (guide, privacy, support) show `support@p3rk5.com`, the one support address for all the apps (the owner, 2026-12-30). Every link to it fills in a subject that says what the mail is and which app it is about, "Support – Time to Sip" (the owner, 2026-12-31); `check.py` refuses one without. `support@stonefoldapp.com`, the one before, must go on receiving mail: copies of Stonefold already on people's devices write to it. None of these changes without the owner.
- **Lists.** Three things or more take a comma before the last "and" or "or": "iPhone, iPad, and Mac" (the owner, 2026-12-31). `check.py` refuses a short list without it.
- **The privacy pages are true or they are changed.** If anything about hosting, mail or an app changes what is known about a person, the page changes first, with its date.
- **The look is the owner's.** Colours, the opening, the background, the koi and the way an app is printed don't change without a yes. Choosing an app must look as if nothing was loaded.
- `python3 check.py` is all ok before every commit. When it refuses a word, a link or a changed file, change the check only because the rule itself has changed. After a push: `python3 check.py --live`.
- Look at every changed page in a browser, wide and at phone width, light and dark, and in Safari, before calling it done.

## Stonefold: claims are promises

Before a sentence about privacy, encryption or security is written or changed, read the house rules (`HOUSE-RULES.md` §4, in Stonefold's own folder on the owner's Mac) and the app's `SPEC.md` §6. A page says only what both allow that day. `checks/stonefold.py` refuses most of what follows.

- **Sync and sharing** are said only in the words of the app's own Help. No sync sentence says "end-to-end", or that only your devices hold the key.
- **The lock.** By default anyone who can unlock the device can open the app, and a page says so wherever the lock is described. A passphrase is something a person may add to the budget or the notes, and nothing is said of what it withstands. Nothing says the device's hardware guards a key.
- **Lost keys.** Nothing suggests we can get back what a person has lost the key to. "Recovery sheet" is the app's name for a page a person prints, and the only use of that word.
- **Your data** "lives" on your devices and in your own iCloud; it never "stays" there, since what is shared reaches the people it is shared with.
- **"Data Not Collected"** is what the App Store's label says, and no page says it: a new claim is the owner's to add.
- **The price** is $29.99, paid once, for iPhone, iPad, and Mac, with no trial and no in-app purchase. No other figure. Updates aren't mentioned; if they ever are, only as included, never as all future ones.
- **A feature is described once it is built** and in `SPEC.md`. No "coming" or "later", no date, no season. No iPhone or Mac is named by model; the lowest systems are iOS 26 and macOS 26. "iPhone, iPad, and Mac", with the comma.
- **No page names or links the App Store** until version 1.0.1 is out (the owner, 2026-12-29). `README.md` says how the button comes back.
- **Names.** The app is Stonefold, the bare word, but "Stonefold: Budget & Planner" where the list of apps names it. The names of the five apps it grew from appear nowhere. No Files, Logins, Authenticator, flashcards, recipes, timers or game: they left the app, and no page brings them back.
- **Apple's names** are written as Apple writes them, and Apple's current pages are read before a claim that rests on them, not remembered.
- **The brand.** The mark, the drawn name and the font made from it are the owner's: only the colour of the stones follows the look. The font, `theme.js`, `backdrop.js`, `look.js` and the guide's search are pinned by their contents in `checks/stonefold.py`: change one on purpose, read the difference, then pin it again. The scripts that draw the font and the icons, and that strip a picture of its hidden notes, are in stonefoldapp.com's repository, in `scripts/`.
- **Pictures of the app** are made from made-up data, in both looks, and carry no hidden notes.
- **The guide is short on purpose:** What it does, How it works, and the questions a shopper asks. The app's own Help teaches the rest. "What it does" keeps step with the App Store description.

## The Books I Keep and Time to Sip

Neither has a price or a store button until the owner says so. `checks/books_sip.py` has the words their pages don't use. The books and the answers in their pictures are made up.
