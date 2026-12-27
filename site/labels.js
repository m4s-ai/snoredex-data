"use strict";

// Display words for catalogue tokens and source links. The tables come from scripts/labels.py through the page's
// data-labels block, so the table and the static card pages use one set of words.
const LABELS = JSON.parse(document.getElementById("data-labels").textContent);

function siteKey(url) {
  let host;
  try {
    host = new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return null;
  }
  const labels = host.split(".");
  const cut = labels.length > 2 && /^(?:co|com|or|ne|go|ac)$/.test(labels.at(-2)) ? 3 : 2;
  return {host, key: labels.at(-cut), fallback: labels.slice(-cut).join(".")};
}

function siteName(url) {
  const site = siteKey(url);
  if (!site) return url;
  return LABELS.siteNames[site.host] || LABELS.siteNames[site.key] || site.fallback;
}

// Site name plus what the link is ("eBay listing", "Cardmarket image"); a repeat reads "eBay listing (2)"
// (owner, 2026-12-02). The site name always leads, never the URL (owner, 2026-11-28).
function siteLinks(urls) {
  const seen = new Map();
  return urls.map((url) => {
    const site = siteKey(url);
    const kind = /\.(?:jpe?g|png|webp|gif)(?:[?#]|$)/i.test(url) ? "image"
      : site && (LABELS.siteKinds[site.host] || LABELS.siteKinds[site.key]);
    const name = [siteName(url), kind].filter(Boolean).join(" ");
    const count = (seen.get(name) || 0) + 1;
    seen.set(name, count);
    return [count > 1 ? `${name} (${count})` : name, url];
  });
}

function displayValue(value) {
  if (!value) return value;
  return LABELS.values[value] || LABELS.finishes[value] || LABELS.patterns[value] || (/^[a-z0-9-]+$/.test(value)
    ? value[0].toUpperCase() + value.slice(1).replace(/-/g, " ") : value);
}
