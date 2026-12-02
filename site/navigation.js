"use strict";

// Only this site's collection can be a card's return target, including under a Pages subpath.
function collectionReturnURL(value) {
  const fallback = new URL("index.html#collection", location.href);
  if (!value) return fallback.href;
  try {
    const url = new URL(value, location.href);
    const directory = new URL("./", fallback).pathname;
    if (url.href.startsWith(fallback.origin + "/") &&
        (url.pathname === fallback.pathname || url.pathname === directory)) return url.href;
  } catch { /* An invalid URL uses the collection fallback. */ }
  return fallback.href;
}

function cardDetailURL(item, returnTo) {
  return "card.html?" + new URLSearchParams({item, return: collectionReturnURL(returnTo)});
}
