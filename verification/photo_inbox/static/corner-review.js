"use strict";

// The corner review (owner, 2026-12-24): one waiting frame after the other, full screen and without scrolling. Each
// corner fills a quarter of the screen, magnified and brightened, because a dark border on a dark backdrop
// cannot be judged on a small title image. Uses inbox.js's helpers and its approval.

const REVIEW_SPAN = 0.22;  // a quarter shows this share of the card's width
const REVIEW_MARGIN = 0.35;  // photo around the frame that is loaded, in card widths: room to correct a corner
// where the corner sits in its quarter, from the outer edge: most of the picture runs along the card's sides
const REVIEW_ANCHOR = 0.3;
const review = {items: [], item: null, found: null, quad: null, view: null, next: null};

const reviewWaiting = () => [...field("jobs").children].filter((item) => !item.querySelector(".corners-check").hidden);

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

// loaded ahead while the owner looks at the photo before it; a failure shows when it is that photo's turn
function preloadReview() {
  const item = review.items[1];
  review.next = item ? {item, loading: loadReview(item)} : null;
  if (review.next) review.next.loading.catch(() => {});
}

function reviewView(name) {
  review.view = name;
  field("review-corners").hidden = name !== "corners";
  field("review-cover").hidden = name !== "cover";
  field("review-question").hidden = name !== "question";
  field("review-actions").hidden = !["corners", "cover"].includes(name);
  field("review-approve").hidden = field("review-look").hidden = false;
  field("review-look").textContent = name === "cover" ? "Ecken" : "Titelbild";
  field("review-hint").textContent = {
    corners: "Die Linie muss auf der Kartenkante liegen. Sonst schiebe das Foto unter der Ecke zurecht.",
    cover: "Titelbild wird geladen …"}[name] || "";
}

function openReview(first) {
  const waiting = reviewWaiting();
  const start = Math.max(0, waiting.indexOf(first));
  review.items = [...waiting.slice(start), ...waiting.slice(0, start)];
  review.next = null;
  field("review").showModal();
  showReview();
}

async function showReview() {
  const [item] = review.items;
  if (!item) return field("review").close();
  Object.assign(review, {item, found: null, quad: null});
  reviewView("loading");
  field("review-error").textContent = "";
  field("review-title").textContent = review.items.length === 1 ? "Letzter Rahmen" : `Noch ${review.items.length} Rahmen`;
  field("review-label").textContent = item.querySelector("form").item.value;
  field("review-hint").textContent = "Foto wird geladen …";
  try {
    const found = await (review.next && review.next.item === item ? review.next.loading : loadReview(item));
    if (review.item !== item || !field("review").open) return;  // skipped or closed meanwhile
    Object.assign(review, {found, quad: found.quad.map((point) => [...point])});
    field("review-reset").hidden = true;
    reviewView("corners");
    drawReview();
    preloadReview();
  } catch (error) {
    if (review.item !== item) return;
    review.next = null;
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
  review.items.shift();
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

const approveReview = () => reviewStep(async (item) => {
  field("review-approve").textContent = "Wird gelesen …";
  try {
    askReview(item, await approveQuad(item, review.quad));
  } finally {
    field("review-approve").textContent = "Freigeben";
  }
});

// what still needs the owner after an approval is asked right here: the number, then an older photo
function askReview(item, job) {
  const number = !item.querySelector(".number-confirm").hidden;
  const duplicate = Boolean(job.ownerPhotoOf) && !(job.ownerPhoto && job.ownerPhoto.specimen === job.ownerPhotoOf.specimen);
  if (!number && !duplicate) return nextReview();
  reviewView("question");
  field("review-asked").textContent = item.querySelector(number ? ".number-status" : ".duplicate-status").textContent;
  field("review-number").hidden = !number;
  field("review-duplicate").hidden = number;
  if (number) showNumberStrip(item);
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

const answerReview = (step) => reviewStep(async (item) => askReview(item, await step(item)));

field("review-corners").append(...[0, 1, 3, 2].map((index) => {  // reading order: top left, top right, bottom left, bottom right
  const canvas = Object.assign(document.createElement("canvas"), {tabIndex: 0});
  canvas.dataset.corner = index;
  canvas.setAttribute("role", "img");
  canvas.addEventListener("pointerdown", (event) => dragReviewCorner(event, canvas, index));
  canvas.addEventListener("keydown", (event) => nudgeReviewCorner(event, index));
  return canvas;
}));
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
field("review-number-ok").onclick = () => answerReview(sendNumberConfirmation);
field("review-replace").onclick = () => answerReview((item) => sendOwnerPhoto(item, "replace"));
field("review-keep").onclick = () => answerReview((item) => sendOwnerPhoto(item, "keep"));
document.querySelectorAll(".review-later").forEach((button) => { button.onclick = nextReview; });
window.addEventListener("resize", () => review.found && field("review").open && drawReview());
