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

function cardDetailLinker(returnTo) {
  const params = new URLSearchParams({item: "", return: collectionReturnURL(returnTo)});
  return (item) => {
    params.set("item", item);
    return "card.html?" + params;
  };
}

function cardDetailURL(item, returnTo) {
  return cardDetailLinker(returnTo)(item);
}
