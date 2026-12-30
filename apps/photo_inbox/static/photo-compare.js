"use strict";

// The comparison (owner, 2026-12-24): a printing's present photo and the new one side by side, the same card
// face at the same size, each choice under its photo. A tap magnifies both at the same spot. Uses inbox.js's helpers.

const COMPARE_ZOOM = 3;
const compare = {items: [], item: null, job: null, images: [], zoom: 1, at: [0.5, 0.5], shownAt: 0, next: null};

const compareWaiting = () => [...field("jobs").children].filter((item) => comparable(item.querySelector(".duplicate").job));

function showCompareStart() {
  const count = compareWaiting().length;
  field("compare-start").hidden = !count;
  field("compare-start").textContent = count === 1 ? "1 doppeltes Foto vergleichen" : `${count} doppelte Fotos vergleichen`;
}

// both pictures, or null for one that cannot be shown
function loadPair(job) {
  return Promise.all([oldPhoto(job), newPhoto(job)].map((src) => loadImage(src).catch(() => null)));
}

function preloadCompare() {
  const item = compare.items[1];
  const job = item && item.querySelector(".duplicate").job;
  compare.next = job ? {job, loading: loadPair(job)} : null;
}

// from a waiting photo's own button that one first, then the others; a decision to change comes alone
function openCompare(first) {
  const waiting = compareWaiting();
  const start = waiting.indexOf(first);
  compare.items = first && start < 0 ? [first] : [...waiting.slice(Math.max(start, 0)), ...waiting.slice(0, Math.max(start, 0))];
  field("compare-notes").replaceChildren();
  compare.next = null;
  field("compare").showModal();
  showCompare();
}

function compareReady(ready) {
  field("compare-actions").hidden = !ready;
  field("compare-zoom").hidden = compare.images.some((image) => !image);
  field("compare-replace").disabled = compare.images.some((image) => !image);  // never replaced unseen
}

async function showCompare() {
  const [item] = compare.items;
  if (!item) return field("compare").close();
  const {job} = item.querySelector(".duplicate");
  Object.assign(compare, {item, job, images: [], zoom: 1});
  compareReady(false);
  field("compare").focus();
  field("compare-error").textContent = "";
  field("compare-title").textContent = compare.items.length === 1 ? "Alt und neu vergleichen" : `Noch ${compare.items.length} doppelte Fotos`;
  field("compare-label").textContent = itemLabel(job.itemId);
  const {specimen, recordedAt} = job.ownerPhotoOf;
  field("compare-old-facts").textContent = specimen + (recordedAt ? `, ${DAY.format(new Date(recordedAt))}` : "");
  field("compare-new-facts").textContent = `Hochgeladen ${DAY.format(new Date(job.receivedAt))}`;
  field("compare-replace-hint").textContent = "Das neue Foto wird das Bild des Drucks." + swapText(job.oldPost);
  field("compare-hint").textContent = "Fotos werden geladen …";
  for (const id of ["compare-old", "compare-new"]) field(id).replaceChildren();
  const images = await (compare.next && compare.next.job === job ? compare.next.loading : loadPair(job));
  if (compare.job !== job || !field("compare").open) return;  // closed meanwhile
  Object.assign(compare, {images, shownAt: performance.now()});
  showPane("compare-old", images[0], `Bisheriges Foto ${specimen}`);
  showPane("compare-new", images[1], "Neues Foto");
  compareReady(true);
  zoomCompare(1);
  preloadCompare();
}

function showPane(id, image, alt) {
  if (image) Object.assign(image, {alt, draggable: false});
  field(id).replaceChildren(image || message("Dieses Foto konnte nicht geladen werden.", "error"));
}

function zoomCompare(zoom, at = [0.5, 0.5]) {
  Object.assign(compare, {zoom, at});
  field("compare-zoom").textContent = zoom > 1 ? "Ganze Karte" : "Vergrößern";
  field("compare-hint").textContent = compare.images.some((image) => !image)
    ? "Ohne beide Fotos lässt sich das alte nicht ersetzen."
    : zoom > 1 ? "Ziehen verschiebt beide Fotos, Tippen zeigt wieder die ganze Karte."
    : "Tippe auf eine Stelle, um beide Fotos dort zu vergrößern.";
  drawCompare();
}

const compareWidth = (pane, image) =>
  Math.min(pane.clientWidth, pane.clientHeight * image.naturalWidth / image.naturalHeight) * compare.zoom;

// the picture's edge never leaves the pane's while it is larger; smaller, it is centred
const comparePlace = (room, size, share) => size <= room ? (room - size) / 2 : Math.min(0, Math.max(room - size, room / 2 - share * size));

function drawCompare() {
  compare.images.forEach((image) => {
    if (!image) return;
    const pane = image.parentElement;
    const width = compareWidth(pane, image);
    const height = width * image.naturalHeight / image.naturalWidth;
    Object.assign(image.style, {width: `${width}px`, height: `${height}px`,
      left: `${comparePlace(pane.clientWidth, width, compare.at[0])}px`,
      top: `${comparePlace(pane.clientHeight, height, compare.at[1])}px`});
  });
}

// the spot in the middle, kept where moving it still moves the picture
function moveCompare(pane, image, x, y) {
  const width = compareWidth(pane, image);
  const height = width * image.naturalHeight / image.naturalWidth;
  compare.at = [[x, pane.clientWidth / width], [y, pane.clientHeight / height]].map(([value, share]) =>
    share >= 1 ? 0.5 : Math.min(1 - share / 2, Math.max(share / 2, value)));
  drawCompare();
}

function touchCompare(event, pane) {
  const image = pane.querySelector("img");
  if (!image || event.button) return;
  event.preventDefault();
  pane.setPointerCapture(event.pointerId);
  const [x, y] = compare.at;
  const box = image.getBoundingClientRect();
  let moved = false;
  const follow = (move) => {
    const [dx, dy] = [move.clientX - event.clientX, move.clientY - event.clientY];
    moved = moved || Math.hypot(dx, dy) > 6;
    if (moved && compare.zoom > 1) moveCompare(pane, image, x - dx / box.width, y - dy / box.height);
  };
  const stop = (end) => {
    for (const [name, run] of [["pointermove", follow], ["pointerup", stop], ["pointercancel", stop]]) pane.removeEventListener(name, run);
    if (moved || end.type !== "pointerup") return;
    if (compare.zoom > 1) return zoomCompare(1);
    zoomCompare(COMPARE_ZOOM);
    moveCompare(pane, image, (event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  };
  for (const [name, run] of [["pointermove", follow], ["pointerup", stop], ["pointercancel", stop]]) pane.addEventListener(name, run);
}

function panCompare(event) {
  const step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
  const image = compare.images[0];
  if (!step || compare.zoom === 1 || !image || keyScope() !== field("compare")) return;
  event.preventDefault();
  moveCompare(image.parentElement, image, compare.at[0] + step[0] * 0.08, compare.at[1] + step[1] * 0.08);
}

function nextCompare() {
  compare.items.shift();
  showCompare();
}

// what "Neues nehmen" does to the old photo's post (owner, 2026-12-30), said before the tap
function swapText(post) {
  const texts = {
    planned: () => ` Der Post am ${POST_DATE.format(new Date(post.dueAt))} Uhr geht damit raus, Konten bleiben.`,
    failed: () => " Der gescheiterte Post wartet dann mit dem neuen Foto auf dich.",
    posted: () => " Der veröffentlichte Post behält das alte.",
  };
  texts.held = texts.planned;
  return post && texts[post.state] ? texts[post.state]() : "";
}

// a saved choice always moves on (owner, 2026-12-25); what still stops its intake, such as a post of the old photo
// being sent, waits above the photo list
function noteBlocked(item, job) {
  const note = message(`${itemLabel(job.itemId)}: Neues Foto gewählt, aber noch nicht bereit. ${job.intake.blocked} `, "open");
  note.append(link(`#${item.id}`, "Zum Foto"));
  if (job.oldPost) note.append(" · ", postLink(job.oldPost));
  field("compare-notes").append(note);
}

async function decideCompare(decision) {
  if (performance.now() - compare.shownAt < SETTLE) return;
  const buttons = field("compare-actions").querySelectorAll("button");
  buttons.forEach((button) => { button.disabled = true; });
  field("compare-error").textContent = "";
  let refused = "";
  try {
    const job = await sendOwnerPhoto(compare.item, compare.job, decision);
    if (decision === "replace" && job.intake && job.intake.blocked) noteBlocked(compare.item, job);
  } catch (error) {
    refused = error.message;
  }
  buttons.forEach((button) => { button.disabled = false; });
  compareReady(true);
  if (!field("compare").open) return;
  field("compare-error").textContent = refused;
  if (!refused) nextCompare();
}

document.addEventListener("frameschanged", showCompareStart);
showCompareStart();
field("compare-start").onclick = () => openCompare();
field("compare-close").onclick = () => field("compare").close();
field("compare-keep").onclick = () => decideCompare("keep");
field("compare-replace").onclick = () => decideCompare("replace");
field("compare-later").onclick = nextCompare;
field("compare-zoom").onclick = () => zoomCompare(compare.zoom > 1 ? 1 : COMPARE_ZOOM);
document.addEventListener("keydown", panCompare);
for (const id of ["compare-old", "compare-new"]) field(id).addEventListener("pointerdown", (event) => touchCompare(event, field(id)));
window.addEventListener("resize", () => field("compare").open && drawCompare());
