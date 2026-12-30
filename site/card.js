"use strict";

// The page is complete without this script (#1748). It only points the back link at the view the reader came from.
const backLink = /** @type {HTMLAnchorElement} */ (document.querySelector("#back-to-collection"));
const siteRoot = new URL(".", backLink.href).href;
const cameFrom = collectionReturnURL(document.referrer, siteRoot);
const remembered = collectionReturnURL(rememberedCollection(), siteRoot);
const withoutHash = (url) => url?.split("#")[0];

// A new tab has no memory of its own; its referrer still names the filtered view, without the fragment.
const target = cameFrom && withoutHash(remembered) !== cameFrom ? `${cameFrom}#collection` : remembered;
const internal = document.referrer.startsWith(siteRoot);
if (target && internal) {
  rememberCollection(target);
  backLink.href = target;
}
