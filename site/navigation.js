"use strict";

// The way between the collection and a card page. Card addresses carry no state (#1751): the collection notes its
// own address when a card opens, and the card page's back link reads it.
const RETURN_KEY = "snoredex-collection";

function cardDetailURL(item) {
  return `cards/${item}/`;
}

// Only this site's collection can be a return target, including under a Pages subpath. `root` is the site's root URL.
function collectionReturnURL(value, root) {
  if (!value) return null;
  try {
    const url = new URL(value, root);
    const home = new URL(root);
    if (url.href.startsWith(home.origin + "/") &&
        [home.pathname, home.pathname + "index.html"].includes(url.pathname)) return url.href;
  } catch { /* An invalid URL is no return target. */ }
  return null;
}

// Storage can be blocked; the back link then falls back to the referrer or the plain collection.
function rememberCollection(url) {
  try {
    if (url) sessionStorage.setItem(RETURN_KEY, url);
    else sessionStorage.removeItem(RETURN_KEY);
  } catch { /* See above. */ }
}

function rememberedCollection() {
  try {
    return sessionStorage.getItem(RETURN_KEY);
  } catch {
    return null;
  }
}
