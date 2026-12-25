"use strict";

// The corner review (owner, 2026-12-24): one waiting frame after the other, full screen and without scrolling. Each
// corner fills a quarter of the screen, magnified and brightened, because a dark border on a dark backdrop
// cannot be judged on a small title image. Uses inbox.js's helpers and its approval.

const REVIEW_SPAN = 0.22;  // a quarter shows this share of the card's width
const REVIEW_MARGIN = 0.35;  // photo around the frame that is loaded, in card widths: room to correct a corner
// where the corner sits in its quarter, from the outer edge: most of the picture runs along the card's sides
const REVIEW_ANCHOR = 0.3;
const REVIEW_AHEAD = 2;  // photos loaded while the owner looks at the one before them
const SETTLE = 350;  // ms a new picture must have been in view: a double tap never answers for one unseen
// items: the frames to come, the shown one first; asks: numbers to settle; ask: the one shown;
// doubled: a duplicate was among the frames approved in this round;
// sending: jobs whose approval is under way; refused: item -> the frame the server refused and why
const review = {items: [], item: null, found: null, quad: null, view: null, shownAt: 0, loads: new Map(),
                asks: [], ask: null, doubled: false, sending: new Set(), refused: new Map(), queue: Promise.resolve()};

const reviewWaiting = () => [...field("jobs").children].filter((item) =>
  !item.querySelector(".corners-check").hidden && !review.sending.has(item.dataset.job));

function showReviewStart() {
  const count = reviewWaiting().length;
  field("review-start").hidden = !count;
  field("review-start").textContent = count === 1 ? "1 Kartenrahmen prüfen" : `${count} Kartenrahmen nacheinander prüfen`;
}

const cardWidth = (quad) => Math.hypot(quad[1][0] - quad[0][0], quad[1][1] - quad[0][1]);

function loadImage(src) {
  const image = new Image();
  image.src = src;
  return image.decode().then(() => image, () => { throw new Error("Das Foto konnte nicht geladen werden."); });
}

// the frame's part of the photo at close to full resolution, brightened, with its place in the photo
async function loadCloseup(job, quad, [width, height], margin = REVIEW_MARGIN * cardWidth(quad)) {
  const xs = quad.map((point) => point[0]), ys = quad.map((point) => point[1]);
  const box = [Math.max(0, Math.min(...xs) - margin), Math.max(0, Math.min(...ys) - margin),
               Math.min(width, Math.max(...xs) + margin), Math.min(height, Math.max(...ys) + margin)].map(Math.round);
  return {box, image: await loadImage(`/jobs/${job}/closeup?box=${box.join(",")}`)};
}

async function loadReview(item) {
  const job = item.dataset.job;
  const quad = item.querySelector(".corners-check").quad.map((point) => [...point]);
  const found = await call(`/jobs/${job}/corners`);
  return {quad, size: found.size, closeup: await loadCloseup(job, quad, found.size)};
}

function reviewLoad(item) {
  if (!review.loads.has(item)) {
    const loading = loadReview(item);
    loading.catch(() => review.loads.delete(item));  // shown when it is that photo's turn, then tried again
    review.loads.set(item, loading);
  }
  return review.loads.get(item);
}

// loaded ahead, one after the other, so the photo in turn never waits behind them
async function preloadReview() {
  for (const item of review.items.slice(1, 1 + REVIEW_AHEAD)) await reviewLoad(item).catch(() => {});
}

function reviewView(name) {
  review.view = name;
  field("review-corners").hidden = name !== "corners";
  field("review-cover").hidden = name !== "cover";
  field("review-question").hidden = name !== "question";
  field("review-actions").hidden = !["corners", "cover"].includes(name);
  field("review-approve").hidden = field("review-look").hidden = false;
  field("review-look").textContent = name === "cover" ? "Ecken" : "Titelbild";
  field("review-keys").hidden = name !== "corners";
  field("review-hint").textContent = {
    corners: "Die Linie muss auf der Kartenkante liegen. Sonst schiebe das Foto unter der Ecke zurecht.",
    cover: "Titelbild wird geladen …"}[name] || "";
}

function openReview(first) {
  const waiting = reviewWaiting();
  const start = Math.max(0, waiting.indexOf(first));
  review.items = [...waiting.slice(start), ...waiting.slice(0, start)];
  review.loads.clear();
  Object.assign(review, {asks: [], ask: null, doubled: false});
  field("review").showModal();
  showReview();
}

async function showReview() {
  field("review-error").textContent = "";
  field("review").focus();  // off the button just used: Enter means "Freigeben" again
  if (review.asks.length) return showReviewAsk(review.asks.shift());
  const [item] = review.items;
  if (!item) return review.sending.size ? showReviewRest() : finishReview();
  Object.assign(review, {item, found: null, quad: null});
  reviewView("loading");
  field("review-title").textContent = review.items.length === 1 ? "Letzter Rahmen" : `Noch ${review.items.length} Rahmen`;
  field("review-label").textContent = item.querySelector("form").item.value;
  field("review-hint").textContent = "Foto wird geladen …";
  try {
    const found = await reviewLoad(item);
    if (review.item !== item || !field("review").open) return;  // skipped or closed meanwhile
    const refused = review.refused.get(item);
    Object.assign(review, {found, quad: (refused ? refused.quad : found.quad).map((point) => [...point]),
                           shownAt: performance.now()});
    field("review-reset").hidden = !refused;
    field("review-error").textContent = refused ? refused.message : "";
    reviewView("corners");
    drawReview();
    preloadReview();
  } catch (error) {
    if (review.item !== item) return;
    field("review-actions").hidden = false;  // only "Überspringen": without the photo there is nothing to approve
    field("review-approve").hidden = field("review-look").hidden = field("review-reset").hidden = true;
    field("review-hint").textContent = "";
    field("review-error").textContent = error.message;
  }
}

const reviewScale = (canvas) => Math.min(canvas.clientWidth, canvas.clientHeight) / (REVIEW_SPAN * cardWidth(review.found.quad));

const reviewAnchor = (canvas, index) => [
  canvas.clientWidth * ([0, 3].includes(index) ? REVIEW_ANCHOR : 1 - REVIEW_ANCHOR),
  canvas.clientHeight * (index < 2 ? REVIEW_ANCHOR : 1 - REVIEW_ANCHOR)];

// the corner stays on its anchor; the lines run along the frame's two sides from there
function drawCorner(canvas, index) {
  const {box, image} = review.found.closeup;
  const ratio = window.devicePixelRatio || 1;
  const [width, height] = [canvas.clientWidth, canvas.clientHeight];
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const scale = reviewScale(canvas);
  const [x, y] = review.quad[index];
  const [left, top] = reviewAnchor(canvas, index);
  const context = canvas.getContext("2d");
  context.scale(ratio, ratio);
  context.drawImage(image, left - (x - box[0]) * scale, top - (y - box[1]) * scale,
                    (box[2] - box[0]) * scale, (box[3] - box[1]) * scale);
  context.beginPath();
  const sides = [review.quad[(index + 3) % 4], review.quad[(index + 1) % 4]]
    .map((point) => [left + (point[0] - x) * scale, top + (point[1] - y) * scale]);
  context.moveTo(...sides[0]);
  context.lineTo(left, top);
  context.lineTo(...sides[1]);
  for (const [line, colour] of [[3.5, "rgb(0 0 0 / .55)"], [1.5, "#00e5ff"]]) {
    context.lineWidth = line;
    context.strokeStyle = colour;
    context.stroke();
  }
  canvas.setAttribute("aria-label", `Ecke ${CORNER_NAMES[index]}: ${x}, ${y}`);
}

function drawReview() {
  if (review.view === "corners") [...field("review-corners").children].forEach((canvas) => drawCorner(canvas, Number(canvas.dataset.corner)));
}

function moveReviewCorner(index, x, y) {
  review.quad[index] = [[x, 0], [y, 1]].map(([value, axis]) =>
    Math.round(Math.min(Math.max(value, 0), review.found.size[axis] - 1)));
  field("review-reset").hidden = false;
  drawReview();
}

// the photo follows the finger and the corner stays in place, so the finger never hides what it places
function dragReviewCorner(event, canvas, index) {
  event.preventDefault();
  canvas.focus();
  canvas.setPointerCapture(event.pointerId);
  const [x, y] = review.quad[index];
  const scale = reviewScale(canvas);
  const follow = (move) => moveReviewCorner(index, x - (move.clientX - event.clientX) / scale, y - (move.clientY - event.clientY) / scale);
  const stop = () => canvas.removeEventListener("pointermove", follow);
  canvas.addEventListener("pointermove", follow);
  canvas.addEventListener("pointerup", stop, {once: true});
  canvas.addEventListener("pointercancel", stop, {once: true});
}

function nudgeReviewCorner(event, index) {
  const steps = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
  if (!steps) return;
  event.preventDefault();
  const size = event.shiftKey ? 40 : 4;
  const [x, y] = review.quad[index];
  moveReviewCorner(index, x + steps[0] * size, y + steps[1] * size);
}

function toggleReviewCover() {
  if (review.view === "cover") {
    reviewView("corners");
    return drawReview();
  }
  const cover = field("review-cover");
  cover.style.visibility = "hidden";  // the photo before it must not pass for this one
  cover.onload = () => {
    cover.style.visibility = "";
    if (review.view === "cover") field("review-hint").textContent = "So sieht das Titelbild aus diesen Ecken aus.";
  };
  cover.onerror = () => { if (review.view === "cover") field("review-hint").textContent = "Aus diesen Ecken entsteht kein Titelbild."; };
  cover.src = `/jobs/${review.item.dataset.job}/cover?c=${review.quad.flat().join(",")}`;
  reviewView("cover");
}

function nextReview() {
  if (review.ask) review.ask = null;
  else review.loads.delete(review.items.shift());
  showReview();
}

// one request at a time; a refusal is shown here, not on the photo behind the dialog
async function reviewStep(step) {
  const buttons = field("review").querySelectorAll("button");
  buttons.forEach((button) => { button.disabled = true; });
  field("review-error").textContent = "";
  try {
    await step(review.item);
  } catch (error) {
    field("review-error").textContent = error.message;
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
}

// the next frame shows at once (owner, 2026-12-24: "manchmal bisschen langsam"): saving reads the number, which
// takes seconds. One approval at a time, so the next photos do not wait behind the readings.
function approveReview() {
  if (performance.now() - review.shownAt < SETTLE) return;
  const {item, quad, found: {size}} = review;
  review.sending.add(item.dataset.job);
  review.refused.delete(item);
  review.queue = review.queue.then(() => sendApproval(item, quad, size));
  framesChanged();
  nextReview();
}

async function sendApproval(item, quad, size) {
  const id = item.dataset.job;
  const shown = () => field(item.id) || item;  // the list may have been rendered again meanwhile
  try {
    const job = await approveQuad(item, quad);
    review.doubled = review.doubled || comparable(job);
    // a number that does not match is asked before the next frame; a duplicate waits in its own state
    if (!shown().querySelector(".number-confirm").hidden) review.asks.push({item: shown(), quad, size});
  } catch (error) {
    review.refused.set(item, {quad, message: error.message});
    shown().querySelector(".corners-check-error").textContent = error.message;
    review.items.push(item);  // back in line, with what the owner had set
  }
  review.sending.delete(id);
  framesChanged();
  if (field("review").open && review.view === "rest") showReview();
}

// after the last frame the duplicates approved in this round follow at once (owner, 2026-12-25)
function finishReview() {
  field("review").close();
  if (!review.doubled) return;
  field("hotkeys").close();  // opened while the last number was read, it would keep the keys from the comparison
  openCompare();
}

// every frame is answered, the last numbers are still being read
function showReviewRest() {
  review.item = null;
  reviewView("rest");
  field("review-title").textContent = "Alle Rahmen geprüft";
  field("review-label").textContent = "";
  field("review-hint").textContent = "Die letzten Nummern werden noch gelesen. Du kannst schließen, es läuft weiter.";
}

function showReviewAsk(ask) {
  Object.assign(review, {ask, item: ask.item, quad: ask.quad, found: {size: ask.size}});
  reviewView("question");
  field("review-title").textContent = "Nummer prüfen";
  field("review-label").textContent = ask.item.querySelector("form").item.value;
  field("review-asked").textContent = ask.item.querySelector(".number-status").textContent;
  showNumberStrip(ask.item);
}

// the card's bottom edge, where the collector number is printed, to compare with what was read
async function showNumberStrip(item) {
  const strip = field("review-strip");
  strip.hidden = true;
  const [, , right, left] = review.quad;
  const rise = 0.13 * cardWidth(review.quad) * 88 / 63;
  try {
    const {image} = await loadCloseup(item.dataset.job, [[left[0], left[1] - rise], [right[0], right[1] - rise], right, left],
                                      review.found.size, 0);
    if (review.item !== item) return;
    strip.src = image.src;
    strip.hidden = false;
  } catch { /* the question stands without the picture */ }
}

field("review-corners").append(...[0, 1, 3, 2].map((index) => {  // reading order: top left, top right, bottom left, bottom right
  const canvas = Object.assign(document.createElement("canvas"), {tabIndex: 0});
  canvas.dataset.corner = index;
  canvas.dataset.key = [1, 2, 4, 3][index];  // numbered in reading order
  canvas.setAttribute("role", "img");
  canvas.addEventListener("pointerdown", (event) => dragReviewCorner(event, canvas, index));
  canvas.addEventListener("keydown", (event) => nudgeReviewCorner(event, index));
  return canvas;
}));
// 1 to 4 pick a corner, from the title image too; an arrow key without a corner picks the first one
// (on the document: a focused corner that gets hidden leaves the focus on the page)
document.addEventListener("keydown", (event) => {
  if (keyScope() !== field("review") || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
  const corners = [...field("review-corners").children];
  const key = event.key.startsWith("Arrow") ? "1" : event.key;
  const canvas = corners.find((entry) => entry.dataset.key === key);
  if (!canvas || !["corners", "cover"].includes(review.view)) return;
  event.preventDefault();
  if (review.view === "cover") toggleReviewCover();
  canvas.focus();
});
document.addEventListener("frameschanged", showReviewStart);
showReviewStart();
field("review-start").onclick = () => openReview();
field("review-close").onclick = () => field("review").close();
field("review").addEventListener("close", () => { review.item = null; });
field("review-approve").onclick = approveReview;
field("review-skip").onclick = nextReview;
field("review-look").onclick = toggleReviewCover;
field("review-reset").onclick = () => {
  review.quad = review.found.quad.map((point) => [...point]);
  field("review-reset").hidden = true;
  reviewView("corners");
  drawReview();
};
field("review-number-ok").onclick = () => reviewStep(async (item) => {
  await sendNumberConfirmation(item);
  nextReview();
});
field("review-later").onclick = nextReview;
window.addEventListener("beforeunload", (event) => { if (review.sending.size) event.preventDefault(); });
window.addEventListener("resize", () => review.found && field("review").open && drawReview());
