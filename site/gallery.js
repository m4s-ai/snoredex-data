"use strict";

const cards = JSON.parse(document.querySelector("#gallery-data").textContent);
const artworkOrder = document.querySelector("#artwork-order");
let orderedCards = cards;
const container = document.querySelector("#gallery-cards");
const toggle = document.querySelector("#binder-toggle");
const controls = document.querySelector("#binder-controls");
const settings = document.querySelector("#binder-settings");
const previous = document.querySelector("#binder-prev");
const next = document.querySelector("#binder-next");
const position = document.querySelector("#binder-position");
const dialog = document.querySelector("#card-dialog");
let binder = false;
let rows = 3;
let columns = 3;
let order = "page";
let spread = 0;
let opener;
const social = fetch("data/social.json").then((response) => response.ok ? response.json() : []).catch(() => []);

// A printing's detail-page link, and its published posts once data/social.json has loaded.
function printingLinks(card, sources) {
  const section = document.querySelector("#card-posts");
  const list = element("ul");  // one list per opening: a callback of an earlier opening finds its list detached
  section.querySelector("ul").replaceWith(list);
  section.hidden = true;
  if (!card.id.startsWith("item-")) return;  // an open research hypothesis has no detail page
  sources.append(linkItem("Card detail page", `card.html?item=${encodeURIComponent(card.id)}`));
  social.then((cards) => {
    if (!list.isConnected) return;
    const posts = socialPosts(cards.find((row) => row.itemId === card.id));
    for (const post of posts) {
      const item = element("li");
      item.append(socialLink(...post));
      list.append(item);
    }
    section.hidden = posts.length === 0;
  });
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function linkItem(label, href) {
  const link = element("a", label);
  link.href = href;
  const item = element("li");
  item.append(link);
  return item;
}

// A card-shaped stand-in that still says which printing this is.
function placeholder(card) {
  const box = element("span", "", "gallery-placeholder");
  box.append(element("strong", [card.printedSetCode || card.setCode, card.number].filter(Boolean).join(" ")),
    element("span", card.language), element("span", "No image yet"));
  return box;
}

function picture(card, detail = false) {
  const path = detail ? card.preview : card.thumbnail;
  if (!path) return placeholder(card);
  const image = element("img");
  image.alt = detail ? card.name : "";
  image.decoding = "async";
  if (card.imageSizes?.length) {
    const sizes = detail ? card.imageSizes.filter((size) => size.width >= 600) : card.imageSizes;
    image.srcset = sizes.map((size) => `${size.path} ${size.width}w`).join(", ");
    image.sizes = detail ? "(max-width: 36rem) 224px, 320px" : "(max-width: 40rem) 50vw, 320px";
    image.width = card.imageWidth;
    image.height = card.imageHeight;
    image.style.maxWidth = `${Math.floor(card.imageWidth / window.devicePixelRatio)}px`;
    image.style.marginInline = "auto";
  }
  if (!detail) image.loading = "lazy";
  image.addEventListener("error", () => {
    image.replaceWith(placeholder(card));
  });
  image.src = path;
  return image;
}

function openCard(card, button) {
  opener = button;
  document.querySelector("#card-title").textContent = card.name;
  document.querySelector("#card-picture").replaceChildren(picture(card, true));
  if (card.imageScope === "representative") {
    document.querySelector("#card-picture").append(element("p", "Representative card image"));
  }
  const facts = document.querySelector("#card-facts");
  facts.replaceChildren();
  for (const [label, value] of cardFacts({
    set: card.set, code: [card.printedSetCode || card.setCode, card.number].filter(Boolean).join(" "),
    language: card.language, release: card.date && displayDate(card.date, card.datePrecision, card.approximate),
    edition: card.edition, finish: card.finish, foilPattern: card.foilPattern, rarity: card.rarity,
    artist: card.artist, markings: card.markings.join(", "), distribution: card.distribution, cardSize: card.cardSize,
    status: card.kind === "verified-printing" ? displayValue(card.status) : `Open research · ${displayValue(card.status)}`,
  })) {
    facts.append(element("dt", label), element("dd", value));
  }
  const note = document.querySelector("#card-note");
  note.textContent = card.note || "";
  note.hidden = !card.note;
  const sources = document.querySelector("#card-sources");
  sources.replaceChildren();
  for (const [label, url] of siteLinks(card.sources.filter((url) => /^https?:\/\//i.test(url)))) {
    sources.append(linkItem(label, url));
  }
  if (card.imageSource) {
    sources.append(linkItem(card.imageScope === "representative"
      ? "Retained representative image" : "Retained exact-printing image", card.imageSource));
  }
  printingLinks(card, sources);
  dialog.showModal();
}

dialog.addEventListener("close", () => {
  document.querySelector("#card-picture").replaceChildren();
  opener?.focus();
});

function tile(card) {
  const button = element("button", "", "gallery-card");
  button.type = "button";
  button.dataset.cardId = card.id;
  button.setAttribute("aria-label", [card.name, card.set, card.number, card.language,
    card.edition, displayValue(card.finish), displayValue(card.foilPattern), card.distribution,
    card.kind === "verified-printing" ? "" : "Open research"].filter(Boolean).join(", "));
  const caption = element("span", "", "gallery-caption");
  caption.append(element("strong", card.set || "Unknown set"),
    element("span", [card.printedSetCode || card.setCode, card.number].filter(Boolean).join(" ")),
    element("span", [card.language, card.edition].filter(Boolean).join(" · ")),
    element("span", card.artist || "Unknown artist"));
  button.append(picture(card), caption);
  button.addEventListener("click", () => openCard(card, button));
  return button;
}

function render() {
  container.classList.toggle("binder-scroll", binder);
  if (!binder) {
    container.replaceChildren(...orderedCards.map(tile));
    return;
  }
  const pageSize = rows * columns;
  const spreadSize = 2 * pageSize;
  const count = Math.max(1, Math.ceil(cards.length / spreadSize));
  const grid = element("div", "", "binder-grid");
  grid.style.setProperty("--columns", columns);
  for (let slot = 0; slot < spreadSize; slot++) {
    const card = orderedCards[spread * spreadSize + slot];
    const cell = card ? tile(card) : element("span", "", "binder-empty");
    const offset = order === "page" ? slot % pageSize : slot % (2 * columns);
    const side = order === "page" ? Math.floor(slot / pageSize) : Math.floor(offset / columns);
    const row = order === "page" ? Math.floor(offset / columns) : Math.floor(slot / (2 * columns));
    cell.style.gridArea = `${row + 1} / ${offset % columns + 1 + side * (columns + 1)}`;
    grid.append(cell);
  }
  container.replaceChildren(grid);
  position.textContent = `${spread + 1} / ${count}`;
  previous.disabled = spread === 0;
  next.disabled = spread + 1 === count;
}

artworkOrder.addEventListener("change", () => {
  orderedCards = artworkOrder.value === "descending"
    ? [...cards].sort((left, right) => right.artworkNumber - left.artworkNumber)
    : cards;
  spread = 0;
  render();
});

toggle.addEventListener("click", () => {
  binder = !binder;
  toggle.setAttribute("aria-pressed", binder);
  controls.hidden = !binder;
  render();
});

settings.addEventListener("submit", (event) => {
  event.preventDefault();
  rows = settings.elements.rows.valueAsNumber;
  columns = settings.elements.columns.valueAsNumber;
  order = settings.elements.order.value;
  spread = 0;
  render();
});

settings.querySelectorAll("[data-size]").forEach((preset) => {
  preset.addEventListener("click", () => {
    settings.elements.rows.value = preset.dataset.size;
    settings.elements.columns.value = preset.dataset.size;
    settings.requestSubmit();
  });
});

previous.addEventListener("click", () => { spread--; render(); });
next.addEventListener("click", () => { spread++; render(); });
render();
