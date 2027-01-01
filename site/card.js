"use strict";

// The page is complete without this script (#1748). It only points the ways back to the collection at the view
// the reader came from.
const backLinks = /** @type {NodeListOf<HTMLAnchorElement>} */ (document.querySelectorAll("#menu-collection, #back-to-collection"));
const siteRoot = new URL(".", backLinks[0].href).href;
const cameFrom = collectionReturnURL(document.referrer, siteRoot);
const remembered = collectionReturnURL(rememberedCollection(), siteRoot);
const withoutHash = (url) => url?.split("#")[0];

// A new tab has no memory of its own; its referrer still names the filtered view, without the fragment.
const target = cameFrom && withoutHash(remembered) !== cameFrom ? `${cameFrom}#collection` : remembered;
const internal = document.referrer.startsWith(siteRoot);
if (target && internal) {
  rememberCollection(target);
  for (const link of backLinks) link.href = target;
}
