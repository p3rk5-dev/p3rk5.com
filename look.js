/* Remembers the look on the apps' pages. It reaches no network.

   The front page keeps nothing, and neither do Mail's and Otto's. The pages of Stonefold, The Books I Keep and Time to
   Sip do keep one word, "tide" or "frost", and only after the reader has changed the look: with the theme key on their
   guide, privacy and support pages (see pages/theme.js), and here, at the three apps' own addresses, by typing or in
   what help prints. Opened at one of those addresses, this page wears the look the word names, so that it and the other
   pages always agree. Until there is a word, every page follows the device.

   Choosing an app on the front page writes nothing down. If the reader chose a look there, it is written when they open
   one of an app's other pages, so that the next page looks the same. Nothing is written before the reader has pressed or
   typed something. */
(() => {
  "use strict";

  const root = document.documentElement;
  const remembers = (path) => /^\/(?:stonefold|thebooksikeep|timetosip)\//.test(path);

  const keep = () => {
    if (window.navigator.userActivation && !window.navigator.userActivation.hasBeenActive) return;
    try {
      window.localStorage.setItem("theme", root.getAttribute("data-theme") === "light" ? "frost" : "tide");
    } catch (unavailable) {
      /* Private windows may refuse. The look still changes for this page. */
    }
  };

  if (remembers(window.location.pathname)) {
    let word = null;
    try {
      word = window.localStorage.getItem("theme");
    } catch (unavailable) {
      word = null;
    }
    if (word === "frost") root.setAttribute("data-theme", "light");
    if (word === "tide") root.setAttribute("data-theme", "dark");
  }

  /* The address changes in place as an app is chosen (see "Addresses" in script.js), so it is read each time. */
  const leaving = (event) => {
    if (event.button > 1 || !root.hasAttribute("data-theme")) return;
    const link = event.target instanceof Element && event.target.closest("a[href]");
    if (link && !link.dataset.cmd && link.origin === window.origin && remembers(link.pathname)) keep();
  };
  document.addEventListener("click", leaving);
  document.addEventListener("auxclick", leaving);

  new MutationObserver(() => {
    if (remembers(window.location.pathname)) keep();
  }).observe(root, { attributes: true, attributeFilter: ["data-theme"] });
})();
