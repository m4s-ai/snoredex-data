"use strict";

const select = (selector) => document.querySelector(selector);
const itemId = new URLSearchParams(location.search).get("item");
const title = select("main h1");
const status = select("#card-status");
const back = select("#back-to-collection");
back.href = collectionReturnURL(new URLSearchParams(location.search).get("return"));

async function readJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path);
  return response.json();
}

async function readSocial() {
  try {
    const {shares: rows} = await readJSON("data/social.json");
    if (!Array.isArray(rows) || rows.some((row) => typeof row?.itemId !== "string")) return;
    const matches = rows.filter((row) => row.itemId === itemId);
    if (!matches.length) return null;
    const [row] = matches;
    const postFields = ["instagramPosts", "facebookPosts", "threadsPosts"];
    if (matches.length !== 1 || typeof row.specimenId !== "string" || !/^SPEC-\d+$/.test(row.specimenId)
        || !Array.isArray(row.instagramPosts)
        || postFields.some((field) => Object.hasOwn(row, field) && !Array.isArray(row[field]))) return;
    return row;
  } catch {
    // A failed request or malformed document leaves the verified card available.
    return undefined;
  }
}

function imageFor(item, images, social) {
  const prepared = images.galleryImages.find((entry) => entry.itemId === item.itemId);
  const owner = social && images.assets.find((asset) =>
    asset.path.startsWith(`verification/specimens/${social.specimenId}.`) &&
    asset.imageScope === "exact-printing");
  if (owner?.preview && (!prepared || prepared.source !== owner.path || prepared.scope !== "exact-printing")) {
    return {path: owner.preview, exact: true};
  }
  if (prepared?.images.length) {
    return {path: prepared.images.at(-1).path, exact: prepared.scope === "exact-printing", stamp: prepared.stamp};
  }
  const asset = images.assets.find((entry) => entry.assetId === item.imageAssetId);
  const path = asset?.preview || asset?.path;
  return {path: path?.startsWith("images/") ? path : null, exact: asset?.imageScope === "exact-printing"};
}

// A local name that differs from the English one carries the English name with it (#1517).
function cardName(item) {
  const local = item.localCardName;
  return local && local !== item.cardName ? `${local} (${item.cardName})` : item.cardName;
}

function showImage({path, exact, stamp}, name) {
  const photo = select("#card-photo");
  const caption = select("#image-caption");
  if (!path) {
    caption.textContent = "Image unavailable";
    return;
  }
  photo.onerror = () => {
    photo.hidden = true;
    select("#image-stamp").hidden = true;
    caption.textContent = "Image unavailable";
  };
  photo.alt = `Card front: ${name}`;
  photo.src = path;
  photo.hidden = false;
  const label = select("#image-stamp");
  label.textContent = stamp || "";
  label.hidden = !stamp;
  caption.textContent = exact ? "" : stamp ? `Representative card image, stamped: ${stamp}` : "Representative card image";
}

function showFacts(facts) {
  for (const [label, value] of facts) {
    const term = document.createElement("dt");
    const detail = document.createElement("dd");
    term.textContent = label;
    detail.textContent = value;
    select("#card-facts").append(term, detail);
  }
}

function showLinks(section, links) {
  for (const [label, url, platform] of links) {
    const item = document.createElement("li");
    const link = platform ? socialLink(label, url, platform) : Object.assign(
      document.createElement("a"), {href: url, textContent: label});
    item.append(link);
    select(`${section} ul`).append(item);
  }
  select(section).hidden = links.length === 0;
}

function showCard(item, sets, artwork, evidence) {
  const edition = sets.setEditions.find((entry) => entry.setEditionId === item.setEditionId);
  const set = sets.localSets.find((entry) => entry.localSetId === edition?.localSetId);
  const code = sets.setEditionCodes.find((entry) => entry.setEditionId === item.setEditionId);
  const language = sets.localizations.find((entry) => entry.localizationId === edition?.localizationId);
  const name = cardName(item);
  const number = [item.collectorNumber, item.collectorNumberDenominator].filter(Boolean).join("/");
  title.textContent = [name, number, language?.displayName, displayValue(item.finish), displayValue(item.foilPattern)]
    .filter(Boolean).join(" · ");
  document.title = `${title.textContent} · Snoredex`;
  const datedBy = Object.hasOwn(item, "releaseDate") ? item
    : sets.releaseEvents.find((entry) => entry.releaseEventId === edition?.releaseEventId);
  showFacts(cardFacts({
    set: set?.localSetName, code: [code?.printedSetCode || set?.localSetCode, number].filter(Boolean).join(" "),
    language: language?.displayName,
    release: displayDate(datedBy?.releaseDate, datedBy?.releaseDatePrecision, datedBy?.releaseApproximate),
    edition: item.edition, finish: item.finish, foilPattern: item.foilPattern, rarity: item.rarity?.display,
    artist: artwork?.artist, markings: item.markings.map((mark) => mark.text).join(", "),
    distribution: item.distribution?.name, cardSize: item.cardSize,
    status: item.itemKind === "verified-printing" ? displayValue(item.finishVerificationStatus) : "Open research"}));
  showLinks("#card-evidence", siteLinks((evidence?.sourceLinks || []).filter((url) => /^https?:\/\//i.test(url))));
}

// The same card in other languages, editions and finishes: one base set, one collector number, one
// card text. Japanese and other separately numbered releases keep their own set and are not mixed in.
function showSiblings(item, printings, sets) {
  const editions = new Map(sets.setEditions.map((entry) => [entry.setEditionId, entry]));
  const localSets = new Map(sets.localSets.map((entry) => [entry.localSetId, entry]));
  const languages = new Map(sets.localizations.map((entry) => [entry.localizationId, entry]));
  const base = (entry) => localSets.get(editions.get(entry.setEditionId)?.localSetId)?.baseSetCode;
  const language = (entry) => languages.get(editions.get(entry.setEditionId)?.localizationId);
  const key = (entry) => [base(entry), entry.collectorNumber, entry.workId].join("|");
  const group = printings.filter((entry) => entry.active && entry.itemKind === "verified-printing"
    && key(entry) === key(item))
    .sort((a, b) => (language(a)?.displayOrder ?? 99) - (language(b)?.displayOrder ?? 99)
      || String(a.edition).localeCompare(String(b.edition)) || String(a.finish).localeCompare(String(b.finish)));
  const list = select("#card-siblings ul");
  for (const entry of group) {
    // Markings separate printings that otherwise read alike (an error or a stamp).
    const label = [language(entry)?.displayName, entry.edition, displayValue(entry.finish),
      displayValue(entry.foilPattern), ...entry.markings.map((mark) => mark.text)].filter(Boolean).join(" · ");
    const row = document.createElement("li");
    if (entry.itemId === item.itemId) {
      row.textContent = label;
      row.setAttribute("aria-current", "page");
    } else {
      row.append(Object.assign(document.createElement("a"),
        {href: cardDetailURL(entry.itemId, back.href), textContent: label}));
    }
    list.append(row);
  }
  select("#card-siblings").hidden = group.length < 2;
}

// The published site carries each printing's rows in cards/<itemId>/facts.json, one small file instead
// of four large ones (#1479). Without it (a local preview, an unknown id) the full files answer.
async function readCardData() {
  if (/^item-[0-9a-f-]+$/.test(itemId || "")) {
    const response = await fetch(`cards/${itemId}/facts.json`);
    if (response.ok) {
      const facts = await response.json();
      return [facts.printings, facts.sets, facts.images, facts.evidence];
    }
  }
  return Promise.all(["printings", "sets", "images", "evidence"].map((file) => readJSON(`data/${file}.json`)));
}

async function loadCard() {
  const socialRequest = readSocial();
  const [printings, sets, images, evidence] = await readCardData();
  const item = printings.printings.find((entry) => entry.itemId === itemId);
  if (!item?.active) {
    status.textContent = item ? "This printing is no longer in the active collection." : "Printing not found.";
    return;
  }
  showCard(item, sets, images.artworks?.find((entry) => entry.artworkGroupId === item.artworkGroupId),
    evidence.printingEvidence.find((entry) => entry.itemId === itemId));
  showSiblings(item, printings.printings, sets);
  const name = cardName(item);
  const image = imageFor(item, images);
  showImage(image, name);
  status.hidden = true;
  select("#card-content").hidden = false;

  const social = await socialRequest;
  if (social === undefined) {
    status.textContent = "Published posts could not be loaded.";
    status.hidden = false;
  } else if (social) {
    const photo = imageFor(item, images, social);
    if (photo.path !== image.path) showImage(photo, name);
    showLinks("#card-posts", socialPosts(social));
  }
}

loadCard().catch(() => { status.textContent = "Card details could not be loaded. Try reloading this page."; });
