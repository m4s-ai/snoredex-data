"use strict";

const OFFLINE = "Keine Verbindung. Ist das Handy im Heim-WLAN?";
const STALL_MS = 60000;  // an upload may take long, but not stay silent this long
const field = (id) => document.getElementById(id);
const DATE = new Intl.DateTimeFormat("de-DE", {dateStyle: "medium", timeStyle: "short"});
const BERLIN = "Europe/Berlin";
const POST_DATE = new Intl.DateTimeFormat("de-DE", {dateStyle: "medium", timeStyle: "short", timeZone: BERLIN});
const POST_OFFSET = new Intl.DateTimeFormat("en", {timeZone: BERLIN, timeZoneName: "longOffset"});
const DAY = new Intl.DateTimeFormat("de-DE", {dateStyle: "medium"});
const STAGE_NAMES = {none: "kein eigenes Foto", assigned: "hochgeladen, zugeordnet", filed: "verarbeitet",
                     online: "online", ready: "bereit für Instagram", partial: "Teilweise veröffentlicht", posted: "gepostet"};
const state = {overview: null, labels: new Map(), catalogue: false, canPost: false, runner: false, accounts: [], refused: {}};

function message(text, kind) {
  const line = document.createElement("li");
  line.className = kind || "";
  line.textContent = text;
  return line;
}

function link(href, text) {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.textContent = text;
  if (!href.startsWith("#")) { anchor.target = "_blank"; anchor.rel = "noopener noreferrer"; }
  return anchor;
}

// a printing's links: its card page, its short link and its posts
function printingLinks(row) {
  const links = [link(row.card, "Kartenseite")];
  if (row.shortUrl) links.push(link(row.shortUrl, "Kurzlink"));
  row.posts.forEach((post, index) => links.push(link(post, `Instagram ${index + 1}`)));
  return links;
}

// a photo's preview, replaced by a line of text when there is none
function showPreview(image, src, alt, missing) {
  image.alt = alt;
  image.onerror = () => image.replaceWith(missing);
  image.src = src;
}

async function call(url, options) {
  const response = await fetch(url, options).catch(() => { throw new Error(OFFLINE); });
  const reply = await response.json();
  if (!response.ok) throw new Error(reply.error || `Fehler (HTTP ${response.status})`);
  return reply;
}

// one file per request, so each photo is its own job and the service holds one file at a time
function send(file, onProgress) {
  return new Promise((resolve) => {
    const request = new XMLHttpRequest();
    request.open("POST", "/uploads");
    request.setRequestHeader("Content-Type", "application/octet-stream");
    let timer;
    const alive = () => { clearTimeout(timer); timer = setTimeout(() => request.abort(), STALL_MS); };
    const lost = (error) => resolve({ok: false, lost: true, reply: {error}});
    request.upload.onprogress = (event) => {
      alive();
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    request.onloadend = () => clearTimeout(timer);
    request.onload = () => {
      let reply = {};
      try { reply = JSON.parse(request.responseText); } catch { /* waitress answers 413 itself */ }
      if (request.status === 413) reply.error = "Bitte wähle ein Foto bis 200 MB.";
      resolve({ok: request.status < 300, reply, status: request.status});
    };
    request.onerror = () => lost(OFFLINE);
    request.onabort = () => lost("Die Verbindung hängt, der Upload wurde abgebrochen.");
    alive();
    request.send(file);
  });
}

// The photo's format by its first bytes, as the service tells it (photo_kind, is_dng in app.py)
async function photoKind(file) {
  const read = async (from, size) => new DataView(await file.slice(from, from + size).arrayBuffer());
  try {
    const head = await read(0, 8);
    if (head.getUint16(0) === 0xffd8 && head.getUint8(2) === 0xff) return "jpg";
    const little = head.getUint32(0) === 0x49492a00;
    if (!little && head.getUint32(0) !== 0x4d4d002a) return null;
    const ifd = head.getUint32(4, little);
    const count = (await read(ifd, 2)).getUint16(0, little);
    const entries = await read(ifd + 2, 12 * count);
    for (let i = 0; i < count; i += 1) if (entries.getUint16(12 * i, little) === 50706) return "dng";  // DNGVersion
  } catch { /* too short or unreadable: the service says what is wrong */ }
  return null;
}

// iPhones can hand a DNG over named .jpeg, so every upload line shows the ending of the real format
function nameAs(name, ending) {
  const fits = {dng: /\.dng$/i, jpg: /\.jpe?g$/i}[ending];
  return !fits || fits.test(name) ? name : `${name.replace(/\.[^.]*$/, "")}.${ending}`;
}

async function upload(event) {
  event.preventDefault();
  const files = [...field("photos").files];
  if (!files.length) {
    field("chosen").textContent = "Bitte zuerst Fotos auswählen.";
    return;
  }
  const button = event.target.querySelector("button");
  button.disabled = field("photos").disabled = true;
  field("transfers").replaceChildren();
  const unsent = new DataTransfer();  // what a lost connection kept from arriving stays selected (#1738)
  for (const file of files) {
    const name = nameAs(file.name, await photoKind(file));
    const line = field("transfers").appendChild(message(`${name}: wird hochgeladen …`));
    const result = await send(file, (part) => { line.textContent = `${name}: ${Math.round(part * 100)} %`; });
    if (!result.ok) {
      if (result.lost) unsent.items.add(file);
      line.className = "error";
      line.textContent = `${name}: ${result.reply.error || `Fehler (HTTP ${result.status})`}`;
    } else {
      line.className = "ok";
      line.textContent = `${name}: ${result.reply.existing ? "schon vorhanden" : "neu im Eingang"}`;
    }
  }
  button.disabled = field("photos").disabled = false;
  field("photos").files = unsent.files;
  showChosen();
  if (unsent.files.length) button.textContent = "Erneut versuchen";
  await refresh();
}

function showChosen() {
  const count = field("photos").files.length;
  field("chosen").textContent = count ? `${count} ${count === 1 ? "Foto" : "Fotos"} gewählt.` : "Noch keine Fotos gewählt.";
  field("upload").querySelector("button").textContent = "Hochladen";
}

// tabs after the WAI-ARIA tabs pattern: automatic activation, arrows, Home and End, one hash per tab.
// The hash names the tab (#fotos), never the panel's id, so the browser neither scrolls nor focuses it.
const TABS = [...document.querySelectorAll('[role="tab"]')];
const tabName = (tab) => tab.getAttribute("aria-controls").replace("panel-", "");

function activate(name, focus) {
  const tab = TABS.find((entry) => tabName(entry) === name) || TABS[0];
  for (const entry of TABS) {
    const selected = entry === tab;
    entry.setAttribute("aria-selected", String(selected));
    entry.tabIndex = selected ? 0 : -1;
    field(entry.getAttribute("aria-controls")).hidden = !selected;
  }
  if (focus) tab.focus();
  else tab.scrollIntoView({block: "nearest", inline: "nearest"});  // enlarged text makes the bar scroll (#1740)
  // the runs change on the server (the nightly round, a run finishing): opening the tab reads them anew (#685);
  // only this read-only tab, since a reload of Fotos would drop a description being typed
  if (tabName(tab) === "laeufe") showRuns();
}

function follow() {
  const target = decodeURIComponent(location.hash.slice(1));
  if (target.startsWith("job-")) {
    activate("fotos");
    const job = field(target);
    if (job) job.scrollIntoView({block: "start"});
    return;
  }
  if (target.startsWith("post-SPEC-")) return showPost(target.replace("post-", ""));
  activate(target || "hochladen");
  window.scrollTo(0, 0);
}

function onTabKey(event) {
  const index = TABS.indexOf(event.target);
  const moves = {ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: TABS.length - 1};
  if (!(event.key in moves)) return;
  event.preventDefault();
  const next = TABS[(moves[event.key] + TABS.length) % TABS.length];
  history.replaceState(null, "", "#" + tabName(next));
  activate(tabName(next), true);
}

// an iPhone keyboard shrinks the visible viewport, not the layout one: a quarter gone means it is open
if (window.visualViewport) {
  visualViewport.addEventListener("resize", () =>
    document.body.classList.toggle("keyboard", visualViewport.height < innerHeight * .75));
}

function showCount(id, count) {
  const badge = field(id);
  badge.hidden = !count;
  badge.textContent = count;
}

function itemLabel(itemId) {
  const row = state.overview && state.overview.rows.find((entry) => entry.itemId === itemId);
  return row ? row.label : itemId || "";
}

function jobItem(job) {
  const item = field("job-template").content.firstElementChild.cloneNode(true);
  item.dataset.job = job.id;
  item.id = `job-${job.id}`;
  item.querySelector(".photo").href = `/jobs/${job.id}/preview?size=1600`;
  showPreview(item.querySelector("img"), `/jobs/${job.id}/preview?size=400`, `Foto ${job.file}, Auftrag ${job.id.slice(0, 8)}`,
              "Keine Vorschau für dieses Foto.");
  item.querySelector(".when").textContent = `${job.file.endsWith(".dng") ? "DNG" : "JPEG"} · ${DATE.format(new Date(job.receivedAt))}`;
  const form = item.querySelector("form");
  form.specimen.value = job.specimenHint || "";
  form.item.value = itemLabel(job.itemId);
  wirePicker(form.item, item.querySelector(".picks"));
  showItemSuggestion(item, job);
  form.note.value = job.note || "";
  showBase(form, job);
  form.addEventListener("submit", (event) => describe(event, item));
  const remove = item.querySelector(".delete");
  remove.hidden = !state.catalogue || Boolean(job.filedAs);
  remove.addEventListener("click", () => toTrash(item));
  const open = item.querySelector(".corners-open");
  resetCorners(item, job);
  open.addEventListener("click", () => toggleCorners(item, open));
  item.querySelector(".corners-check-review").onclick = () => openReview(item);
  item.querySelector(".corners-check-photo").onclick = () => openReview(item);
  item.querySelector(".corners-check-approve").onclick = () => approveAgentCorners(item);
  item.querySelector(".corners-check-adjust").onclick = () => {  // the editor replaces the check, not beside it
    item.querySelector(".corners-check").hidden = true;
    open.hidden = false;
    toggleCorners(item, open);
  };
  item.querySelector(".number-confirm").onclick = () => confirmNumber(item);
  item.querySelector(".duplicate-pair").onclick = () => openCompare(item);
  item.querySelector(".duplicate-compare").onclick = () => openCompare(item);
  item.querySelector(".intake-start").onclick = () => startIntake(item);
  showJob(item, job);
  return item;
}

// an agent's candidate printings (#710): never prefilled, so saving a note cannot assign one unseen.
// Each candidate is a card with its picture; the owner's tap on it saves that printing at once (owner,
// 2026-12-20): no field focus, so the phone keyboard stays shut, and the next suggested photo comes into view
function showItemSuggestion(item, job) {
  const box = item.querySelector(".item-agent");
  const suggestion = !job.itemId && !job.filedAs ? job.itemSuggestion : null;
  box.hidden = !suggestion;
  if (!suggestion) return;
  const form = item.querySelector("form");
  const several = suggestion.candidates.length > 1;
  box.querySelector(".item-agent-status").textContent = `Von ${suggestion.by} vorgeschlagen` +
    (several ? ", der beste zuerst" : "") + `. Gelesen: ${suggestion.reading}. Tippe den richtigen Druck an, das speichert ihn.`;
  box.querySelector(".item-agent-picks").replaceChildren(...suggestion.candidates.map((itemId) => {
    const row = state.overview && state.overview.rows.find((entry) => entry.itemId === itemId);
    const button = document.createElement("button");
    button.type = "button";  // never the form's default button: Enter in a field must not assign a candidate
    if (row) button.append(...printingFace(row));
    else button.textContent = itemLabel(itemId);
    button.onclick = () => form.reportValidity() && save(item, itemId, true);
    const line = document.createElement("li");
    line.append(button);
    return line;
  }));
}

// the next photo below whose `box` (an agent's suggestion) still waits, so a run of them needs no scrolling;
// false when there is none
function showNextWaiting(item, box) {
  let next = item.nextElementSibling;
  while (next && next.querySelector(box).hidden) next = next.nextElementSibling;
  if (next) next.scrollIntoView({block: "start", behavior: "smooth"});
  return Boolean(next);
}

// --- printing picker: every typed word must match, German language names and "Stempel" included ---

const LANGUAGES_DE = {"English": "Englisch", "German": "Deutsch", "French": "Französisch", "Italian": "Italienisch",
  "Spanish (Europe)": "Spanisch (Europa)", "Spanish (Latin America)": "Spanisch (Lateinamerika)",
  "Portuguese": "Portugiesisch", "Japanese": "Japanisch", "Chinese (Simplified)": "Chinesisch (vereinfacht)",
  "Chinese (Traditional)": "Chinesisch (traditionell)", "Korean": "Koreanisch", "Indonesian": "Indonesisch",
  "Thai": "Thailändisch", "Russian": "Russisch", "Dutch": "Niederländisch", "Polish": "Polnisch"};
const PICK_LIMIT = 30;
const fold = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function pickText(row) {
  if (!row.pickText) {
    const stamp = row.marks && row.marks.length ? " stempel stamp markierung" : "";
    row.pickText = fold(`${row.label} ${LANGUAGES_DE[row.language] || ""}${stamp}`);
  }
  return row.pickText;
}

// a printing's picture, title and details, shared by the picker's hits and an agent's candidates
function printingFace(row) {
  const parts = row.label.split(" · ");
  const head = parts.shift();
  if (parts[0] === row.language) parts.shift();
  const image = document.createElement("img");
  image.alt = "";
  image.loading = "lazy";
  if (row.preview) image.src = row.preview;
  const text = document.createElement("span");
  const title = document.createElement("strong");
  title.textContent = `${head} · ${LANGUAGES_DE[row.language] || row.language}`;
  const details = document.createElement("span");
  details.textContent = parts.join(" · ");
  text.append(title, details);
  return [image, text];
}

function pickButton(row, input, list) {
  const button = document.createElement("button");
  button.type = "button";
  button.append(...printingFace(row));
  button.onmousedown = (event) => event.preventDefault();  // keeps the focus, so the list survives the click
  button.onclick = () => {
    input.value = row.label;
    list.hidden = true;
    input.focus();  // a pick by keyboard leaves the focus on the field, not on a hidden hit
  };
  const line = document.createElement("li");
  line.append(button);
  return line;
}

function showPicks(input, list) {
  const words = fold(input.value).split(/[\s·,]+/).filter(Boolean);
  const rows = state.overview && words.length ? state.overview.rows : [];
  const hits = rows.filter((row) => row.label !== input.value && words.every((word) => pickText(row).includes(word)));
  const items = hits.slice(0, PICK_LIMIT).map((row) => pickButton(row, input, list));
  if (hits.length > PICK_LIMIT) items.push(message(`… und ${hits.length - PICK_LIMIT} weitere: genauer tippen.`, "more"));
  if (words.length && !hits.length && !state.labels.has(input.value)) items.push(message("Kein Druck passt zu allen Wörtern.", "more"));
  list.replaceChildren(...items);
  list.hidden = !items.length;
}

function wirePicker(input, list) {
  input.addEventListener("input", () => showPicks(input, list));
  // closes only when the focus leaves field and hits together: Tab reaches the hits from the keyboard
  list.parentNode.addEventListener("focusout", (event) => {
    if (!list.parentNode.contains(event.relatedTarget)) list.hidden = true;
  });
  list.parentNode.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      list.hidden = true;
      input.focus();
    }
    // ArrowDown from the field enters the hits, the arrows walk them, ArrowUp from the first goes back
    const stops = [input, ...list.querySelectorAll("button")];
    const step = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (!step || list.hidden || stops.length < 2) return;
    event.preventDefault();
    stops[Math.min(Math.max(stops.indexOf(document.activeElement) + step, 0), stops.length - 1)].focus();
  });
}

// --- intake run (#659): filed, merged, published and linked without an agent ---

const STEP_NAMES = {intake: "Übernahme", merge: "Merge", publish: "Veröffentlichen", alias: "Kurzlink",
                    "alias-pr": "Kurzlink eintragen"};
const stepName = (step) => STEP_NAMES[step] || step;

function intakeText(intake) {
  const run = intake.run || {};
  if (run.status === "queued") return "Übernahme wartet auf ihren Lauf.";
  if (run.status === "running") return `Übernahme läuft: ${stepName(run.step)}.`;
  if (run.status === "done" && run.keeps) {  // a further piece of evidence (#675): no short link, no draft
    return `Übernommen als ${run.specimen}, als weiterer Beleg; das Hauptfoto bleibt ${run.keeps}` +
      (run.publish === false ? "." : ", veröffentlicht.");
  }
  if (run.status === "done") {
    return `Übernommen als ${run.specimen}` + (run.replaces ? `, ersetzt ${run.replaces}` : "") +
      `, veröffentlicht, Kurzlink ${run.alias}.`;
  }
  if (run.status === "failed") return `Übernahme angehalten bei ${stepName(run.step)}: ${run.error}`;
  return intake.blocked ? `Noch nicht bereit: ${intake.blocked}` : "Bereit zur Übernahme, sonst nachts automatisch.";
}

function showIntake(item, job) {
  const box = item.querySelector(".intake");
  // a waiting comparison already says what is missing, right under the photo
  box.hidden = !job.intake || (Boolean(job.filedAs) && !job.intake.run) || comparable(job);
  if (box.hidden) return;
  const status = (job.intake.run || {}).status;
  const line = box.querySelector(".intake-status");
  line.textContent = intakeText(job.intake);
  if (job.intake.blocked && !status && ownerDecision(job) === "replace" && job.oldPost) line.append(" ", postLink(job.oldPost));
  line.className = `intake-status ${status === "failed" ? "error" : status === "done" ? "ok" : ""}`;
  const start = box.querySelector(".intake-start");
  start.hidden = Boolean(job.intake.blocked) || ["queued", "running", "done"].includes(status);
  start.textContent = status === "failed" ? "Erneut versuchen" : "Übernehmen";
}

// what the server answers about a job after any change: the number line and the intake box follow it
function showJob(item, job) {
  setState(item, job);
  showNumber(item, job);
  showDuplicate(item, job);
  showIntake(item, job);
  showLock(item, job);
}

// an approval holds for one printing (#672): while a run holds it, printing and corners stay as approved
function showLock(item, job) {
  const locked = job.intake && job.intake.locked;
  const hint = item.querySelector(".locked");
  item.querySelector("form").item.disabled = Boolean(locked);
  hint.textContent = locked || "";
  hint.hidden = !locked;
  if (!locked) return;
  const open = item.querySelector(".corners-open");
  open.hidden = true;
  open.setAttribute("aria-expanded", "false");
  item.querySelector(".corners").hidden = true;
  item.querySelector(".corners-check").hidden = true;
}

async function startIntake(item) {
  try {
    showIntake(item, await call(`/jobs/${item.dataset.job}/intake`, {method: "POST"}));
  } catch (error) {
    item.querySelector(".intake-status").textContent = error.message;
  }
  await showRuns();  // the Läufe tab and its count follow the run just queued (#685)
}

// --- a printing that already shows the owner's own photo: decided in the comparison (photo-compare.js) ---

const ownerDecision = (job) => job.ownerPhotoOf && job.ownerPhoto && job.ownerPhoto.specimen === job.ownerPhotoOf.specimen ? job.ownerPhoto.decision : null;
const pendingDuplicate = (job) => Boolean(job.ownerPhotoOf) && !ownerDecision(job) && !(job.intake && job.intake.locked);
// only approved corners make the card face that is compared with the present photo
const comparable = (job) => pendingDuplicate(job) && Boolean(job.corners);

// a planned post waiting for the photo that replaces its picture (owner, 2026-12-30)
function heldText(post) {
  if (!post) return "";
  if (post.state === "held") return ` Der Post am ${POST_DATE.format(new Date(post.dueAt))} Uhr geht mit dem neuen Foto raus, wenn es bis dahin übernommen ist.`;
  return post.state === "missed" ? " Der Termin des Posts ist vorbei. Nach der Übernahme planst du ihn neu ein." : "";
}

const postLink = (post) => link(`#post-${post.specimen}`, "Zum Post");

function duplicateText(job, decision) {
  const shown = job.ownerPhotoOf.specimen;
  if (decision === "replace") return `Dieses Foto ersetzt dein bisheriges Foto ${shown}.${heldText(job.oldPost)}`;
  if (decision === "keep") return `Dein Foto ${shown} bleibt. Dieses wird nur als Beleg abgelegt.`;
  return `Dieser Druck zeigt schon dein Foto ${shown}.` +
    (job.corners ? "" : " Gib zuerst die Ecken frei, dann lassen sich beide vergleichen.");
}

function showDuplicate(item, job) {
  const box = item.querySelector(".duplicate");
  const shown = job.ownerPhotoOf;
  box.job = job;  // what the comparison shows and a choice there is for (#1470)
  box.hidden = !shown;
  if (!shown) return;
  const decision = ownerDecision(job);
  const status = box.querySelector(".duplicate-status");
  status.textContent = duplicateText(job, decision);
  status.className = `duplicate-status ${decision ? "ok" : "open"}`;
  const open = Boolean(job.corners) && !(job.intake && job.intake.locked);
  const pair = box.querySelector(".duplicate-pair");
  pair.hidden = !open;
  if (open) {
    pair.querySelector(".duplicate-old").src = shown.preview || oldPhoto(job);
    pair.querySelector(".duplicate-new").src = newPhoto(job);
  }
  const compare = box.querySelector(".duplicate-compare");
  compare.hidden = !open;
  compare.textContent = decision ? "Entscheidung ändern" : "Alt und neu vergleichen";
  compare.className = `duplicate-compare ${decision ? "quiet" : "primary"}`;
}

const oldPhoto = (job) => `/jobs/${job.id}/owner-photo?specimen=${job.ownerPhotoOf.specimen}`;
const newPhoto = (job) => `/jobs/${job.id}/face?c=${job.corners.flat().join(",")}`;  // another frame, another picture

async function sendOwnerPhoto(item, seen, decision) {
  const job = await call(`/jobs/${seen.id}/owner-photo`,  // the server refuses a choice for anything else (#1470)
                         {method: "POST", headers: {"Content-Type": "application/json"},
                          body: JSON.stringify({decision, itemId: seen.itemId, specimen: seen.ownerPhotoOf.specimen})});
  showJob(item, job);
  framesChanged();
  if (seen.oldPost) showPosts();  // the choice may have taken its post along or put it back
  return job;
}

// --- number check (#658): what Tesseract read against the printing, a guard only ---

function numberText(check, confirmed) {
  const read = check.read.join(", ");
  if (check.result === "match") return `Nummer gelesen: ${check.expected}. Passt zum Druck.`;
  if (check.result === "unreadable") return `Nummer nicht lesbar${read ? ` (gelesen: ${read})` : ""}. Das hält nichts auf.`;
  if (check.result === "unavailable") return "Nummernprüfung nicht verfügbar (kein Tesseract). Das hält nichts auf.";
  return confirmed ? `Gelesen ${read}, erwartet ${check.expected}: von dir als richtig bestätigt.`
    : `Nummer passt nicht: gelesen ${read}, erwartet ${check.expected}. Prüfe die Zuordnung oder bestätige sie.`;
}

function showNumber(item, job) {
  const box = item.querySelector(".number");
  const check = !job.filedAs && job.numberCheck && job.numberCheck.itemId === job.itemId ? job.numberCheck : null;
  box.hidden = !check;
  if (!check) return;
  Object.assign(box.dataset, {item: check.itemId, checked: check.checkedAt});  // the reading a confirmation is for
  const pending = check.result === "mismatch" && !job.numberConfirmedAt;
  const status = box.querySelector(".number-status");
  status.textContent = numberText(check, Boolean(job.numberConfirmedAt));
  status.className = `number-status ${pending ? "error" : check.result === "match" ? "ok" : ""}`;
  box.querySelector(".number-confirm").hidden = !pending;
}

async function sendNumberConfirmation(item) {
  const shown = item.querySelector(".number").dataset;
  const job = await call(`/jobs/${item.dataset.job}/number`,
                         {method: "POST", headers: {"Content-Type": "application/json"},
                          body: JSON.stringify({itemId: shown.item, checkedAt: shown.checked})});
  showJob(item, job);
  return job;
}

async function confirmNumber(item) {
  if (!confirm("Die gelesene Nummer passt nicht zum Druck. Ist die Zuordnung trotzdem richtig?")) return;
  try {
    await sendNumberConfirmation(item);
  } catch (error) {
    item.querySelector(".number-status").textContent = error.message;
  }
}

// --- card corners (#657): suggested, dragged on the phone, approved for intake ---

// another printing drops the approval on the server; the editor starts over from the next suggestion
function resetCorners(item, job) {
  showCornerCheck(item, job);
  const open = item.querySelector(".corners-open");
  // a frame to check has its own buttons; the opener comes back once it is approved or adjusted
  open.hidden = !job.itemId || Boolean(job.filedAs) || !item.querySelector(".corners-check").hidden;
  open.textContent = job.corners ? "Ecken freigegeben · prüfen" : "Ecken festlegen";
  if (job.corners) return;
  const panel = item.querySelector(".corners");
  panel.hidden = true;
  delete panel.dataset.ready;
  panel.querySelectorAll(".handle").forEach((handle) => handle.remove());
  open.setAttribute("aria-expanded", "false");
}

// the corner review and the comparison count what waits for them anew
const framesChanged = () => document.dispatchEvent(new Event("frameschanged"));

// an agent's frame waiting for approval (#710): its title image and one tap, the editor only to adjust it
function showCornerCheck(item, job) {
  const box = item.querySelector(".corners-check");
  const quad = job.itemId && !job.corners && !job.filedAs ? job.cornersAgent : null;
  box.hidden = !quad;
  if (!quad) return;
  box.quad = quad;
  const cover = `/jobs/${job.id}/cover?c=${quad.flat().join(",")}`;
  box.querySelector(".corners-check-status").textContent =
    `Ecken von ${job.cornersBy} vorgeschlagen. Sitzt die Karte gerade und ganz im Titelbild, gib sie frei.`;
  const image = box.querySelector(".corners-check-cover");
  image.alt = "Titelbild aus den vorgeschlagenen Ecken";
  image.src = cover;
  box.querySelector(".corners-check-error").textContent = "";
}

// the owner's tap approves the frame the title image shows; a ready photo moves on to the next waiting frame
async function approveAgentCorners(item) {
  const box = item.querySelector(".corners-check");
  const button = box.querySelector(".corners-check-approve");
  button.disabled = true;
  try {
    showAfterApproval(item, await approveQuad(item, box.quad));
  } catch (error) {
    box.querySelector(".corners-check-error").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

async function approveQuad(item, quad) {
  const job = await call(`/jobs/${item.dataset.job}/corners`, {method: "POST", headers: {"Content-Type": "application/json"},
                                                                  body: JSON.stringify({corners: quad})});
  approvedCorners(item, job);
  return job;
}

// after an approval the photo's opener says so
function approvedCorners(sent, job) {
  const item = field(sent.id) || sent;  // the list may have been rendered again while the number was read
  const open = item.querySelector(".corners-open");
  const approved = `Ecken freigegeben am ${DATE.format(new Date(job.cornersApprovedAt))}`;
  item.querySelector(".corners-status").textContent = `${approved}.`;
  open.textContent = `${approved} · prüfen`;
  item.querySelector(".corners").hidden = true;
  open.setAttribute("aria-expanded", "false");
  item.querySelector(".corners-check").hidden = true;
  open.hidden = false;
  showJob(item, job);
  framesChanged();
}

// unless this photo still needs the owner, the next waiting frame shows
function showAfterApproval(item, job) {
  const open = item.querySelector(".corners-open");
  // a duplicate waits in its own state for the comparison and holds up nothing here (owner, 2026-12-24)
  const stays = pendingDuplicate(job) ? !item.querySelector(".number-confirm").hidden : job.intake && job.intake.blocked;
  if (!stays && showNextWaiting(item, ".corners-check")) return;
  open.focus();
  open.scrollIntoView({block: "start", behavior: "smooth"});
}

const CORNER_NAMES = ["oben links", "oben rechts", "unten rechts", "unten links"];

async function toggleCorners(item, open) {
  const panel = item.querySelector(".corners");
  const opening = panel.hidden;
  panel.hidden = !opening;
  open.setAttribute("aria-expanded", String(opening));
  if (!opening || panel.dataset.ready) return;
  const status = panel.querySelector(".corners-status");
  status.textContent = "Suche die Karte …";
  try {
    const found = await call(`/jobs/${item.dataset.job}/corners`);
    panel.dataset.ready = "1";
    cornerEditor(item, panel, found);
  } catch (error) {
    status.textContent = error.message;
  }
}

function startQuad(found) {
  // a copy: dragging must never change the stored suggestion that "Zurücksetzen" returns to
  if (found.approved) return found.approved.map((point) => [...point]);
  if (found.candidates.length) return found.candidates[0].map((point) => [...point]);
  const [width, height] = found.size;  // nothing found: a card-shaped frame in the middle to drag from
  const w = width * 0.5, h = w * 88 / 63, x = (width - w) / 2, y = Math.max(0, (height - h) / 2);
  return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]].map((p) => p.map(Math.round));
}

function cornerEditor(item, panel, found) {
  const job = item.dataset.job;
  const [width, height] = found.size;
  const editor = {quad: startQuad(found), handles: [], panel, job, width, height};
  const photo = panel.querySelector(".frame-photo");
  photo.src = `/jobs/${job}/preview?size=1600`;
  photo.alt = "Foto mit dem Rahmen der Karte";
  panel.querySelector(".frame").setAttribute("viewBox", `0 0 ${width} ${height}`);
  panel.querySelector(".loupe").style.backgroundImage = `url("/jobs/${job}/preview?size=1600")`;
  const stage = panel.querySelector(".stage");
  editor.handles = CORNER_NAMES.map((name, index) => {
    const handle = Object.assign(document.createElement("button"), {type: "button", className: "handle"});
    handle.addEventListener("pointerdown", (event) => dragCorner(event, editor, index));
    handle.addEventListener("keydown", (event) => nudgeCorner(event, editor, index));
    handle.addEventListener("focus", () => showLoupe(editor, index));
    handle.addEventListener("blur", () => { panel.querySelector(".loupe").hidden = true; });
    stage.append(handle);
    return handle;
  });
  showChoices(editor, found);
  cornerStatus(editor, found);
  // assigned, not added: the editor is built again after another printing resets it
  panel.querySelector(".approve").onclick = () => approveCorners(item, editor);
  panel.querySelector(".reset").onclick = () => {
    editor.quad = startQuad({...found, approved: null});
    drawQuad(editor);
    refreshCover(editor);
  };
  drawQuad(editor);
  refreshCover(editor);
}

function cornerStatus(editor, found) {
  const count = found.candidates.length;
  const text = found.approved ? "Freigegebene Ecken." : found.agent ? `Von ${found.agent.by} vorgeschlagen. Prüfe die Ecken und gib sie frei.`
    : count === 1 ? "Karte erkannt. Prüfe die Ecken und gib sie frei."
    : count > 1 ? `${count} Karten erkannt. Tippe die richtige an.` : "Keine Karte erkannt. Ziehe die Ecken auf die Karte.";
  editor.panel.querySelector(".corners-status").textContent = text;
}

function showChoices(editor, found) {
  const choices = editor.panel.querySelector(".choices");
  const more = editor.panel.querySelector(".choices-more");
  more.hidden = found.candidates.length < 2;
  more.open = !found.agent;  // beside an agent's frame the inbox's own guesses stay folded: eight buttons hid the photo
  choices.replaceChildren(...(more.hidden ? [] : found.candidates).map((quad, index) => {
    const button = Object.assign(document.createElement("button"), {type: "button", className: "primary", textContent: index === 0 && found.agent ? found.agent.by : `Karte ${index + 1}`});
    button.addEventListener("click", () => { editor.quad = quad.map((p) => [...p]); drawQuad(editor); refreshCover(editor); });
    return button;
  }));
}

function drawQuad(editor) {
  editor.panel.querySelector(".frame polygon").setAttribute("points", editor.quad.map((p) => p.join(",")).join(" "));
  editor.handles.forEach((handle, index) => {
    const [x, y] = editor.quad[index];
    handle.style.left = `${(100 * x) / editor.width}%`;
    handle.style.top = `${(100 * y) / editor.height}%`;
    handle.setAttribute("aria-label", `Ecke ${CORNER_NAMES[index]}: ${x}, ${y}`);
  });
}

function moveCorner(editor, index, x, y) {
  editor.quad[index] = [Math.round(Math.min(Math.max(x, 0), editor.width - 1)),
                        Math.round(Math.min(Math.max(y, 0), editor.height - 1))];
  drawQuad(editor);
  showLoupe(editor, index);
}

function dragCorner(event, editor, index) {
  event.preventDefault();
  const handle = editor.handles[index];
  const photo = editor.panel.querySelector(".frame-photo");
  handle.setPointerCapture(event.pointerId);
  const follow = (move) => {
    const box = photo.getBoundingClientRect();
    moveCorner(editor, index, ((move.clientX - box.left) / box.width) * editor.width,
               ((move.clientY - box.top) / box.height) * editor.height);
  };
  const stop = () => {
    handle.removeEventListener("pointermove", follow);
    editor.panel.querySelector(".loupe").hidden = true;
    refreshCover(editor);
  };
  handle.addEventListener("pointermove", follow);
  handle.addEventListener("pointerup", stop, {once: true});
  handle.addEventListener("pointercancel", stop, {once: true});
}

function nudgeCorner(event, editor, index) {
  const steps = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
  if (!steps) return;
  event.preventDefault();
  const size = event.shiftKey ? 40 : 4;
  const [x, y] = editor.quad[index];
  moveCorner(editor, index, x + steps[0] * size, y + steps[1] * size);
  clearTimeout(editor.coverTimer);
  editor.coverTimer = setTimeout(() => refreshCover(editor), 600);
}

// a magnified view of the corner, so a fingertip does not hide what it places
function showLoupe(editor, index) {
  const loupe = editor.panel.querySelector(".loupe");
  const [x, y] = editor.quad[index];
  const zoom = 4;
  const box = editor.panel.querySelector(".frame-photo").getBoundingClientRect();
  const scale = (box.width * zoom) / editor.width;
  loupe.hidden = false;
  loupe.style.backgroundSize = `${box.width * zoom}px ${box.height * zoom}px`;
  loupe.style.backgroundPosition = `${60 - x * scale}px ${60 - y * scale}px`;
  loupe.classList.toggle("right", x < editor.width / 2);
}

function refreshCover(editor) {
  const image = editor.panel.querySelector(".cover");
  image.hidden = false;
  image.onerror = () => {
    image.hidden = true;
    editor.panel.querySelector(".corners-status").textContent = "Aus diesen Ecken entsteht kein Titelbild. Bitte prüfen.";
  };
  image.src = `/jobs/${editor.job}/cover?c=${editor.quad.flat().join(",")}`;
}

// busy and error are shown where the click was; a success closes the editor (approvedCorners)
async function approveCorners(item, editor) {
  const button = editor.panel.querySelector(".approve");
  const status = editor.panel.querySelector(".approve-status");
  button.disabled = true;
  button.textContent = "Wird gespeichert und gelesen …";
  status.textContent = "";
  try {
    showAfterApproval(item, await approveQuad(item, editor.quad));
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Ecken freigeben";
  }
}

function setState(item, job) {
  item.dataset.described = job.described;
  const doubled = pendingDuplicate(job);
  const label = job.filedAs ? `übernommen als ${job.filedAs}` : doubled ? "doppelt" : job.described ? "beschrieben" : "ohne Angabe";
  const badge = item.querySelector(".state");
  badge.textContent = label;
  badge.className = "state " + ((job.described && !doubled) || job.filedAs ? "ok" : "open");
}

// what this view showed, so a save changes only the fields the owner edited here (#1470)
function showBase(form, job) {
  form.base = {specimenHint: job.specimenHint || null, note: job.note || "", itemId: job.itemId || null};
}

function describe(event, item) {
  event.preventDefault();
  const typed = event.target.item.value.trim();
  save(item, state.labels.get(typed) || typed);
}

// `picked` is an agent's candidate the owner tapped: saved as is, then the next suggested photo is shown
async function save(item, itemId, picked = false) {
  const form = item.querySelector("form");
  const saved = form.querySelector(".saved");
  const body = JSON.stringify({specimen: form.specimen.value, note: form.note.value, itemId, base: form.base});
  try {
    const reply = await call(`/jobs/${item.dataset.job}`, {method: "POST", headers: {"Content-Type": "application/json"}, body});
    // a filed job keeps the catalogue's SPEC and printing, so show what was stored
    form.specimen.value = reply.specimenHint || "";
    form.item.value = itemLabel(reply.itemId);
    form.note.value = reply.note || "";  // what was stored, so the next save starts from it (#1470)
    showBase(form, reply);
    showItemSuggestion(item, reply);
    resetCorners(item, reply);
    showJob(item, reply);
    saved.className = "saved ok";
    saved.textContent = "Gespeichert.";
    framesChanged();
    if (picked) showNextWaiting(item, ".item-agent");
    showOverview();
  } catch (error) {
    saved.className = "saved error";
    saved.textContent = error.message || "Speichern fehlgeschlagen.";
  }
}

async function toTrash(item) {
  if (!confirm("Dieses Foto in den Papierkorb legen? Dort lässt es sich 30 Tage lang wiederherstellen.")) return;
  try {
    await call(`/jobs/${item.dataset.job}`, {method: "DELETE"});
  } catch (error) {
    item.querySelector(".saved").className = "saved error";
    item.querySelector(".saved").textContent = error.message;
    return;
  }
  await refresh();
}

const JOB_VIEWS = {
  all: () => true,
  open: (job) => !job.described && !job.filedAs,
  unclassified: (job) => !job.itemId && !job.filedAs,
  filed: (job) => Boolean(job.filedAs),
  agent: (job) => Boolean(job.cornersBy && !job.corners && !job.filedAs),
  "item-agent": (job) => Boolean(job.itemSuggestion && !job.itemId && !job.filedAs),
  duplicate: (job) => pendingDuplicate(job),
  blocked: (job) => !job.filedAs && Boolean(job.intake && job.intake.blocked),
};
const forOwner = (job) => JOB_VIEWS.open(job) || JOB_VIEWS.agent(job) || JOB_VIEWS["item-agent"](job) ||
  JOB_VIEWS.duplicate(job) || JOB_VIEWS.blocked(job);

// a job whose record is damaged is left out of the list, never silently (audit, 2026-12-30)
const unreadableNote = (ids) => ids.length ? `${ids.length === 1 ? "Ein Auftrag ist" : `${ids.length} Aufträge sind`} nicht lesbar ` +
  `(${ids.map((id) => id.slice(0, 8)).join(", ")}). Die Dateien liegen unverändert im Datenordner.` : "";

async function showJobs(reading = call("/jobs")) {
  try {
    const reply = await reading;
    state.catalogue = reply.catalogue;
    showCount("count-fotos", reply.jobs.filter(forOwner).length);
    const jobs = reply.jobs.filter(JOB_VIEWS[field("job-view").value]);
    field("jobs").replaceChildren(...jobs.map(jobItem));
    field("jobs-status").textContent = unreadableNote(reply.unreadable) || (jobs.length ? "" : "Keine Fotos.");
    framesChanged();
  } catch {
    field("jobs-status").textContent = "Die Liste konnte nicht geladen werden.";
  }
}

const STAGE_ORDER = Object.keys(STAGE_NAMES);
const hasOwnPhoto = (row) => STAGE_ORDER.indexOf(row.stage) >= STAGE_ORDER.indexOf("filed");
const VIEWS = {all: () => true, own: hasOwnPhoto, missing: (row) => !hasOwnPhoto(row)};

function rowItem(row) {
  const item = field("row-template").content.firstElementChild.cloneNode(true);
  item.dataset.item = row.itemId;
  item.dataset.stage = row.stage;
  const image = item.querySelector("img");
  if (row.preview) { image.src = row.preview; image.alt = `Karte ${row.label}`; } else { image.remove(); }
  item.querySelector(".badge").textContent = STAGE_NAMES[row.stage];
  item.querySelector(".badge").className = `badge stage-${row.stage}`;
  item.querySelector(".label").textContent = row.specimen ? `${row.label} · ${row.specimen}` : row.label;
  const links = printingLinks(row);
  row.jobs.forEach((job) => links.push(link(`#job-${job}`, `Foto ${job.slice(0, 8)}`)));
  item.querySelector(".links").replaceChildren(...links);
  return item;
}

function showCounts(rows) {
  const counts = STAGE_ORDER.map((stage) => {
    const line = message(`${STAGE_NAMES[stage]}: ${rows.filter((row) => row.stage === stage).length}`);
    line.dataset.stage = stage;
    return line;
  });
  field("stage-counts").replaceChildren(...counts);
}

function showRows() {
  if (!state.overview) return;
  const stage = field("stage").value;
  const words = field("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const rows = state.overview.rows.filter(VIEWS[field("view").value])
    .filter((row) => !stage || row.stage === stage)
    .filter((row) => words.every((word) => row.label.toLowerCase().includes(word)));
  field("rows").replaceChildren(...rows.map(rowItem));
  field("rows-status").textContent = `${rows.length} von ${state.overview.rows.length} Drucken`;
}

function showStats() {
  if (!state.overview) return;
  const key = field("group-by").value;
  const groups = new Map();
  for (const row of state.overview.rows) {
    const counts = groups.get(row[key]) || {all: 0, own: 0, online: 0, posted: 0};
    counts.all += 1;
    counts.own += hasOwnPhoto(row) ? 1 : 0;
    counts.online += row.online === true ? 1 : 0;
    counts.posted += row.stage === "posted" ? 1 : 0;
    groups.set(row[key], counts);
  }
  const head = document.createElement("tr");
  for (const title of [key === "set" ? "Set" : "Sprache", "Drucke", "mit Owner-Foto", "online", "gepostet"]) {
    head.appendChild(document.createElement("th")).textContent = title;
  }
  const lines = [...groups].sort((a, b) => b[1].all - a[1].all).map(([name, counts]) => {
    const line = document.createElement("tr");
    for (const value of [name, counts.all, counts.own, state.overview.siteError ? "unbekannt" : counts.online, counts.posted]) {
      line.appendChild(document.createElement("td")).textContent = value;
    }
    return line;
  });
  field("stats").replaceChildren(head, ...lines);
}

async function showOverview() {
  try {
    state.overview = await call("/overview");
  } catch (error) {
    field("overview-status").textContent = error.message;
    return;
  }
  const {dataAsOf, siteError, rows} = state.overview;
  state.labels = new Map(rows.map((row) => [row.label, row.itemId]));
  field("overview-status").textContent = `Datenstand ${DAY.format(new Date(dataAsOf))}.` + (siteError ? ` ${siteError}` : "");
  showCounts(rows);
  showRows();
  showStats();
}

function trashItem(job, keepDays) {
  const item = field("trash-template").content.firstElementChild.cloneNode(true);
  item.dataset.job = job.id;
  showPreview(item.querySelector("img"), `/trash/${job.id}/preview?size=400`,
              `Gelöschtes Foto ${job.file}, Auftrag ${job.id.slice(0, 8)}`, "Keine Vorschau für dieses Foto.");
  const end = new Date(new Date(job.deletedAt).getTime() + keepDays * 86400000);
  // intake may file a job after it was trashed: then it only goes back, never away
  item.querySelector(".when").textContent = job.filedAs
    ? `${job.note || job.file} · übernommen als ${job.filedAs}, bitte wiederherstellen`
    : `${job.note || job.file} · endgültig gelöscht am ${DAY.format(end)}`;
  item.querySelector(".purge").hidden = Boolean(job.filedAs);
  item.querySelector(".restore").addEventListener("click", () => fromTrash(job.id, "POST", "restore"));
  item.querySelector(".purge").addEventListener("click", () => {
    if (confirm("Dieses Foto endgültig löschen? Das lässt sich nicht rückgängig machen.")) fromTrash(job.id, "DELETE", "");
  });
  return item;
}

async function fromTrash(jobId, method, action) {
  try {
    await call(`/trash/${jobId}${action ? "/" + action : ""}`, {method});
  } catch (error) {
    field("trash-status").textContent = error.message;
    return;
  }
  await refresh();
}

async function showTrash(reading = call("/trash")) {
  try {
    const reply = await reading;
    showCount("count-papierkorb", reply.jobs.length);
    field("trash").replaceChildren(...reply.jobs.map((job) => trashItem(job, reply.keepDays)));
    field("trash-status").textContent = unreadableNote(reply.unreadable) || (reply.jobs.length ? "" : "Der Papierkorb ist leer.");
  } catch {
    field("trash-status").textContent = "Der Papierkorb konnte nicht geladen werden.";
  }
}

// the exporter's open points, in the page's language
const OPEN_POINTS = {"Owner review": "Abnahme durch dich",
                     "Register a permanent short link for this card": "Kurzlink anlegen",
                     "Verify the public short link and matching preview": "Kurzlink und Vorschaubild öffnen und prüfen"};
// an order with a target still to go: planned for later, or on its way
const pendingOrder = (post) => Boolean(post.order) && Object.values(post.order.targets)
  .some((target) => !["published", "failed"].includes(target.status));
// open: still to plan; a planned post has left it, so it shows under "Eingeplant" only
const POST_VIEWS = {ready: (post) => ["ready", "partial"].includes(post.stage) && !pendingOrder(post), planned: pendingOrder,
                    posted: (post) => post.stage === "posted", all: () => true};
const byDue = (a, b) => Date.parse(a.order.dueAt) - Date.parse(b.order.dueAt);
const dueLater = (post) => Date.parse(post.order.dueAt) > Date.now();
const POST_DAY = new Intl.DateTimeFormat("en-CA", {timeZone: BERLIN, year: "numeric", month: "2-digit", day: "2-digit"});
const POST_MONTH = new Intl.DateTimeFormat("de-DE", {timeZone: "UTC", month: "long", year: "numeric"});
// a permalink is linked only as https, never as a script URL from the uploader
const safeLink = (href) => typeof href === "string" && href.startsWith("https://");
const onDay = (day) => (post) => postDay(new Date(post.order.dueAt)) === day;
// the targets that went live on this day (when they published, else when the order was due)
const liveOn = (day) => (post) => Object.entries(post.order?.targets || {})
  .filter(([, target]) => target.status === "published" && safeLink(target.permalink)
    && postDay(new Date(target.publishedAt || post.order.dueAt)) === day);
const SITE_NAMES = {ig: "Instagram", fb_page: "Facebook", threads: "Threads"};
const postPlanner = {posts: [], shown: [], selected: null, month: null, day: null, inputs: new Map()};

function postDay(instant) {
  const parts = Object.fromEntries(POST_DAY.formatToParts(instant).map((part) => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

function nextPostDay(posts, now = new Date()) {
  const today = postDay(now);
  const days = posts.filter(pendingOrder).map((post) => postDay(new Date(post.order.dueAt))).sort();
  const last = days.at(-1);
  if (!last || last < today) return today;
  // Calendar arithmetic, independent of the browser's zone and of 23/25-hour Berlin days.
  const next = new Date(`${last}T12:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 1);
  return next.toISOString().slice(0, 10);
}

function showCalendar(planned) {
  const today = postDay(new Date());
  postPlanner.month ||= today.slice(0, 7);
  const first = new Date(`${postPlanner.month}-01T12:00:00Z`);
  const count = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate();
  field("calendar-month").textContent = POST_MONTH.format(first);
  const cells = Array.from({length: (first.getUTCDay() + 6) % 7}, () => document.createElement("span"));
  for (let number = 1; number <= count; number++) {
    const day = `${postPlanner.month}-${String(number).padStart(2, "0")}`;
    const posts = planned.filter(onDay(day));
    const live = postPlanner.posts.filter((post) => liveOn(day)(post).length);
    const button = Object.assign(document.createElement("button"), {type: "button", textContent: number});
    button.dataset.day = day;
    button.classList.toggle("has-post", Boolean(posts.length));
    button.classList.toggle("has-published", Boolean(live.length));
    const published = live.length ? `, ${live.length} veröffentlicht` : "";
    button.setAttribute("aria-label", `${day.split("-").reverse().join(".")}: ${posts.length} Posts${published}`);
    button.setAttribute("aria-pressed", String(postPlanner.day === day));
    if (day === today) button.setAttribute("aria-current", "date");
    button.onclick = () => {
      postPlanner.day = postPlanner.day === day ? null : day;
      showPlanned(planned);
      field("calendar-days").querySelector(`[data-day="${day}"]`).focus();
    };
    cells.push(button);
  }
  field("calendar-days").replaceChildren(...cells);
}

function movePostMonth(delta) {
  const first = new Date(`${postPlanner.month}-01T12:00:00Z`);
  first.setUTCMonth(first.getUTCMonth() + delta);
  postPlanner.month = first.toISOString().slice(0, 7);
  postPlanner.day = null;
  showPlanned(postPlanner.posts.filter(pendingOrder).sort(byDue));
}

// Calendar and agenda stay visible independently of the draft filter.
function showPlanned(planned) {
  showCalendar(planned);
  const day = postPlanner.day;
  const live = day ? postPlanner.posts.filter((post) => liveOn(day)(post).length) : [];
  // a post partly live and partly still sending is listed once, as live; its card shows every target
  const shown = day ? planned.filter(onDay(day)).filter((post) => !live.includes(post)) : planned;
  field("agenda-title").textContent = day ? day.split("-").reverse().join(".") : "Als Nächstes";
  field("agenda-all").hidden = !day;
  field("agenda-empty").hidden = Boolean(shown.length || live.length);
  field("posts-planned").replaceChildren(...live.map((post) => publishedLine(post, day)), ...shown.map((post) => {
    const due = dueLater(post) ? `${POST_DATE.format(new Date(post.order.dueAt))} Uhr` : "wird gesendet";
    const accounts = Object.keys(post.order.targets).map(accountName).join(", ");
    const line = document.createElement("li");
    const button = Object.assign(document.createElement("button"), {type: "button"});
    const image = Object.assign(document.createElement("img"), {alt: "", loading: "lazy"});
    if (post.image || post.preview) image.src = post.image || post.preview;
    else image.hidden = true;
    const text = document.createElement("span");
    text.append(Object.assign(document.createElement("strong"), {textContent: `${due} · `}),
                Object.assign(document.createElement("span"), {className: "agenda-label", textContent: post.label}),
                Object.assign(document.createElement("small"), {textContent: accounts}));
    button.append(image, text);
    button.onclick = () => {
      postPlanner.selected = post.itemId;
      field("post-view").value = "planned";
      listPosts(postPlanner.posts);
      field("post-position").scrollIntoView({block: "nearest"});
      field("posts").querySelector(".post").focus({preventScroll: true});
    };
    line.append(button);
    return line;
  }));
}

// a published post of the chosen day: its live posts, by platform name, each in a new tab
function publishedLine(post, day) {
  const line = Object.assign(document.createElement("li"), {className: "published"});
  const links = Object.assign(document.createElement("span"), {className: "live-links"});
  for (const [account, target] of liveOn(day)(post)) {
    const name = SITE_NAMES[account.split(":", 1)[0]] || accountName(account);
    links.append(link(target.permalink, name));
  }
  line.append(Object.assign(document.createElement("strong"), {textContent: "Veröffentlicht"}),
              Object.assign(document.createElement("span"), {className: "agenda-label", textContent: post.label}), links);
  return line;
}

function postItem(post) {
  const item = field("post-template").content.firstElementChild.cloneNode(true);
  item.dataset.item = post.itemId;
  item.tabIndex = -1;
  const planned = pendingOrder(post);
  const badge = planned ? (dueLater(post) ? "eingeplant" : "wird gesendet") : STAGE_NAMES[post.stage];
  item.querySelector(".badge").textContent = badge;
  item.querySelector(".badge").className = `badge stage-${planned ? "planned" : post.stage}`;
  item.querySelector(".label").textContent = `${post.label} · ${post.draftSpecimen}`;
  const links = printingLinks(post);
  showOrder(item, post);
  if (post.opened === false || post.error) {  // no draft yet: show its catalogue preview without exporting
    const photo = item.querySelector(".photo");
    if (!post.error && post.preview) {
      photo.href = post.card;
      showPreview(photo.querySelector("img"), post.preview, `Katalogvorschau: ${post.label}`, "Vorschau beim Öffnen des Entwurfs.");
    } else photo.textContent = post.error ? "Keine Bildvorschau verfügbar." : "Öffne den Entwurf für die Bildvorschau.";
    item.querySelectorAll("label").forEach((label) => label.remove());
  }
  if (post.opened === false) {  // not built yet (#678): the list starts no exporter, opening builds it
    const open = item.querySelector(".open-draft");
    open.hidden = Boolean(post.swap && post.order);  // it goes out with the new photo, not with this draft
    open.querySelector("button").onclick = () => openDraft(item, post, open.querySelector("button"));
  } else if (post.error) {
    item.querySelector(".todo").className = "todo error";
    item.querySelector(".todo").textContent = post.error;
  } else {
    item.querySelector(".photo").href = post.image;
    const image = item.querySelector("img");
    image.src = post.image;
    image.alt = `Postbild: ${post.alt}`;
    item.querySelector(".caption").value = post.caption;
    item.querySelector(".alt").value = post.alt;
    item.querySelector(".todo").textContent = post.order ? "So geht der Post raus: eingefroren bei der Freigabe."
      : "Vor dem Posten: " + post.open.map((point) => OPEN_POINTS[point] || point).join(" · ");
    const save = link(post.image, "Bild laden");
    save.download = `${post.draftSpecimen}-post.jpg`;
    links.push(save);
    item.querySelector(".slides").replaceChildren(...post.slides.slice(1).map(slideItem));
  }
  item.querySelector(".links").replaceChildren(...links);
  wirePostSwipe(item.querySelector(".photo"));
  return item;
}

function wirePostSwipe(photo) {
  if (!photo) return;
  let start;
  photo.addEventListener("touchstart", (event) => { start = event.touches.length === 1 ? event.touches[0] : null; }, {passive: true});
  photo.addEventListener("touchend", (event) => {
    if (!start) return;
    const dx = event.changedTouches[0].clientX - start.clientX;
    const dy = event.changedTouches[0].clientY - start.clientY;
    if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5) {
      event.preventDefault();
      movePost(dx < 0 ? 1 : -1);
    }
    start = null;
  }, {passive: false});
  photo.addEventListener("touchcancel", () => { start = null; }, {passive: true});
}

async function openDraft(item, post, button) {
  button.disabled = true;
  button.textContent = "Entwurf wird gebaut …";
  try {
    const opened = await call(`/posts/${post.draftSpecimen}`);
    if (!item.isConnected) return;
    postPlanner.posts = postPlanner.posts.map((entry) => entry.itemId === post.itemId ? opened : entry);
    postPlanner.shown = postPlanner.shown.map((entry) => entry.itemId === post.itemId ? opened : entry);
    const replacement = postItem(opened);
    item.replaceWith(replacement);
    replacement.focus({preventScroll: true});
  } catch (error) {
    item.querySelector(".todo").textContent = error.message;
    button.disabled = false;
    button.textContent = "Entwurf öffnen";
  }
}

function slideItem(slide, index) {
  const item = field("slide-template").content.firstElementChild.cloneNode(true);
  item.querySelector(".photo").href = slide.image;
  item.querySelector("img").src = slide.image;
  item.querySelector("img").alt = `Bild ${index + 2}: ${slide.alt}`;
  item.querySelector("textarea").value = slide.alt;
  return item;
}

const TARGET_STATES = {pending: "wartet", queued: "beim Uploader", container_created: "wird verarbeitet", processing: "wird verarbeitet",
                       publishing: "wird veröffentlicht", published: "veröffentlicht", failed: "gescheitert"};
const PLATFORM_NAMES = {instagram: "Instagram", facebook_page: "Facebook-Seite", threads: "Threads"};

function accountName(id) {
  const account = state.accounts.find((entry) => entry.id === id);
  return account ? `${PLATFORM_NAMES[account.platform] || account.platform} ${account.displayName || ""}`.trim() : id;
}

// an order shows each target's state; without one, a post that may be sent gets the send form
function showOrder(item, post) {
  const sent = item.querySelector(".sent");
  if (post.order) {
    const targets = Object.entries(post.order.targets);
    item.querySelector(".targets").replaceChildren(...targets.map(([id, target]) => targetLine(post, id, target, sent)));
    const waiting = targets.every(([, target]) => target.status === "pending" && !target.tried);
    if (waiting && dueLater(post)) {
      sent.textContent = `Eingeplant für ${POST_DATE.format(new Date(post.order.dueAt))} Uhr (Deutschland).`;
      const cancel = item.querySelector(".cancel");
      cancel.hidden = false;
      cancel.addEventListener("click", () => cancelOrder(post, sent));
    }
    if (post.swap) showSwap(sent, post);
    return;
  }
  if (post.swap || post.replacedBy) showSwap(sent, post);
  if (post.replacedBy) return;  // nothing of the old photo is planned while the new one is on its way
  if (!state.canPost || post.error || post.opened === false || !state.accounts.length) return;
  const form = item.querySelector(".send");
  form.hidden = false;
  const saved = postPlanner.inputs.get(post.draftSpecimen);
  form.elements.postDay.value = saved?.day ?? nextPostDay(postPlanner.posts);
  form.elements.postTime.value = saved?.time ?? "20:00";
  form.querySelector(".accounts").replaceChildren(...state.accounts.map((account) => {
    const label = document.createElement("label");
    label.className = "check";
    label.append(Object.assign(document.createElement("input"), {type: "checkbox", name: "account", value: account.id,
                 checked: saved?.accounts ? saved.accounts.includes(account.id) : true}),
                 accountName(account.id));
    return label;
  }));
  form.addEventListener("input", (event) => {
    const inputs = postPlanner.inputs.get(post.draftSpecimen) || {};
    if (event.target.name === "postDay") inputs.day = form.elements.postDay.value;
    if (event.target.name === "postTime") inputs.time = form.elements.postTime.value;
    if (event.target.name === "account") inputs.accounts = [...form.querySelectorAll("input[name=account]:checked")].map((box) => box.value);
    postPlanner.inputs.set(post.draftSpecimen, inputs);
  });
  form.addEventListener("submit", (event) => sendOrder(event, post, sent));
}

// a post whose picture a new photo replaces: what it waits for, or that its time has passed
function showSwap(sent, post) {
  const job = post.replacedBy || post.swap.job;
  const texts = [];
  if (post.order) texts.push("Er geht zu dieser Zeit mit dem neuen Foto raus, wenn es bis dahin übernommen ist.");
  else if (post.swap) texts.push(`Der Termin am ${POST_DATE.format(new Date(post.swap.dueAt))} Uhr ist vorbei.`);
  if (!post.order) texts.push(post.replacedBy ? "Ein neues Foto ersetzt dieses Bild. Sobald es übernommen ist, lässt sich der Post einplanen."
                                               : "Bitte neu einplanen.");
  if (post.swap?.problem) texts.push(`Noch nicht möglich: ${post.swap.problem}`);
  sent.append(` ${texts.join(" ")} `, link(`#job-${job}`, "Zum neuen Foto"));
}

function targetLine(post, id, target, sent) {
  const line = message(`${accountName(id)}: ${TARGET_STATES[target.status] || target.status}`,
                       target.status === "failed" ? "error" : "");
  if (safeLink(target.permalink)) line.append(" · ", link(target.permalink, "Post öffnen"));
  const reason = target.error || target.problem;
  if (reason) line.append(` · ${reason}`);
  if (target.status === "failed") {
    const again = Object.assign(document.createElement("button"), {type: "button", className: "primary", textContent: "Erneut senden"});
    again.addEventListener("click", () => act(`/posts/${post.draftSpecimen}/retry`, {account: id}, sent));
    line.append(" ", again);
  }
  return line;
}

async function act(url, body, sent, method = "POST") {
  try {
    await call(url, {method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    await showPosts();
  } catch (error) {
    sent.textContent = error.message;
  }
}

function berlinPostTime(day, time) {
  const local = `${day}T${time}`;
  const wall = Date.parse(`${local}Z`);
  const offsetAt = (instant) => POST_OFFSET.formatToParts(instant)
    .find((part) => part.type === "timeZoneName").value.slice(3);
  // Check both offsets around a possible clock change. A skipped or repeated time is ambiguous.
  const offsets = new Set([offsetAt(wall - 86400000), offsetAt(wall + 86400000)]);
  const matches = [...offsets].filter((offset) => offsetAt(Date.parse(local + offset)) === offset);
  return matches.length === 1 ? new Date(local + matches[0]).toISOString() : null;
}

async function sendOrder(event, post, sent) {
  event.preventDefault();
  const form = event.target;
  const accounts = [...form.querySelectorAll("input[name=account]:checked")].map((box) => box.value);
  let at = null;
  if (event.submitter?.value !== "now") {
    at = berlinPostTime(form.elements.postDay.value, form.elements.postTime.value);
    if (!at || Date.parse(at) <= Date.now()) {
      sent.textContent = "Wähle eine eindeutige Uhrzeit in der Zukunft (Deutschland).";
      return;
    }
  }
  if (!accounts.length) { sent.textContent = "Wähle mindestens ein Konto."; return; }
  if (!at && !confirm(`${post.label} sofort auf ${accounts.map(accountName).join(", ")} posten? Ein Post lässt sich nicht zurücknehmen.`)) return;
  const buttons = form.querySelectorAll("button");
  buttons.forEach((button) => { button.disabled = true; });
  await act(`/posts/${post.draftSpecimen}/order`, {draft: post.draft, accounts, at}, sent);
  buttons.forEach((button) => { button.disabled = false; });
}

function cancelOrder(post, sent) {
  if (confirm("Die Einplanung zurücknehmen? Der Entwurf bleibt.")) act(`/posts/${post.draftSpecimen}/order`, {}, sent, "DELETE");
}

async function loadAccounts() {
  try {
    state.accounts = (await call("/accounts")).accounts;
  } catch {
    state.accounts = [];
  }
}

function listPosts(posts) {
  postPlanner.posts = posts;
  showCount("count-posts", posts.filter(POST_VIEWS.ready).length);
  const planned = posts.filter(pendingOrder).sort(byDue);
  showPlanned(planned);
  const view = POST_VIEWS[field("post-view").value];
  const shown = [...planned.filter(view), ...posts.filter((post) => !pendingOrder(post) && view(post))];
  postPlanner.shown = shown;
  if (!shown.some((post) => post.itemId === postPlanner.selected)) postPlanner.selected = shown[0]?.itemId;
  showSelectedPost();
  field("posts-summary").textContent = `${posts.filter(POST_VIEWS.ready).length} offen · ${planned.length} eingeplant`;
  field("posts-status").textContent = shown.length ? "" : "Keine Entwürfe in dieser Ansicht.";
}

function showSelectedPost() {
  const index = postPlanner.shown.findIndex((post) => post.itemId === postPlanner.selected);
  field("posts").replaceChildren(...(index < 0 ? [] : [postItem(postPlanner.shown[index])]));
  field("post-navigation").hidden = index < 0;
  field("post-position").textContent = index < 0 ? "" : `${index + 1} von ${postPlanner.shown.length}`;
  field("post-prev").disabled = index <= 0;
  field("post-next").disabled = index < 0 || index >= postPlanner.shown.length - 1;
}

// a link to one post (#post-SPEC-...), in the current view or else in the one that holds every post
function showPost(specimen) {
  activate("posts");
  const post = postPlanner.posts.find((entry) => entry.draftSpecimen === specimen);
  if (post) {
    if (!postPlanner.shown.includes(post)) field("post-view").value = "all";
    postPlanner.selected = post.itemId;
    listPosts(postPlanner.posts);
    field("posts").scrollIntoView({block: "start"});
  } else if (postPlanner.posts.length) field("posts-status").textContent = `Zu ${specimen} gibt es keinen Post mehr.`;
}

function movePost(delta) {
  const index = postPlanner.shown.findIndex((post) => post.itemId === postPlanner.selected);
  const next = postPlanner.shown[index + delta];
  if (!next) return;
  postPlanner.selected = next.itemId;
  showSelectedPost();
}

function onPostKey(event) {
  if (field("panel-posts").hidden || event.defaultPrevented) return;
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (event.target.closest('input, textarea, select, [contenteditable], [role="tablist"], .post-calendar, dialog')) return;
  const delta = {ArrowLeft: -1, ArrowRight: 1}[event.key];
  if (!delta) return;
  event.preventDefault();
  movePost(delta);
  field("posts").querySelector(".post")?.focus({preventScroll: true});
}

async function showPosts() {
  try {
    const {posts, canPost} = await call("/posts");
    state.canPost = canPost;
    listPosts(posts);
    // the drafts never wait for the uploader, which can take a minute; the send forms follow its accounts,
    // drawn from a fresh list, since a plan may have been taken back meanwhile
    if (canPost && !state.accounts.length) {  // again after a failed attempt
      await loadAccounts();
      if (state.accounts.length) return showPosts();
    }
    // a post on its way is followed until every target is published or failed
    const moving = posts.some((post) => pendingOrder(post) && !dueLater(post));
    clearTimeout(state.followPosts);
    if (moving) state.followPosts = setTimeout(showPosts, 15000);
  } catch (error) {
    field("posts-status").textContent = error.message || "Die Entwürfe konnten nicht geladen werden.";
  }
}

// --- intake runs (#685): what each job's run records, grouped, the newest first; it starts only a retry ---

const RUN_GROUPS = {"runs-active": ["queued", "running"], "runs-failed": ["failed"], "runs-done": ["done"]};
const RUN_STATES = {queued: "wartet", running: "läuft", failed: "angehalten", done: "fertig"};
const ORIGINS = {button: "per „Übernehmen“", night: "aus der nächtlichen Runde"};
const when = (value) => value ? DATE.format(new Date(value)) : null;
// a refused retry keeps its reason at its run, across every refresh, until a retry goes through
const refusedText = (jobId) => state.refused[jobId] ? `Nicht neu gestartet: ${state.refused[jobId]}` : "";

function runTimes(run) {
  const parts = ORIGINS[run.origin] ? [ORIGINS[run.origin]] : [];
  if (when(run.startedAt)) parts.push(`Start ${when(run.startedAt)}`);
  else if (when(run.queuedAt)) parts.push(`wartet seit ${when(run.queuedAt)}`);
  if (when(run.finishedAt)) parts.push(`Ende ${when(run.finishedAt)}`);
  if (run.aliasReused) parts.push("vorhandenen Kurzlink wiederverwendet");
  return parts.join(" · ");
}

function runSteps(run) {
  const done = (run.done || []).map(stepName);
  const now = run.step && run.status !== "done" ? `${RUN_STATES[run.status]} bei ${stepName(run.step)}` : RUN_STATES[run.status];
  return done.length ? `${now} · erledigt: ${done.join(", ")}` : now;
}

function runItem(run) {
  const item = field("run-template").content.firstElementChild.cloneNode(true);
  item.dataset.job = run.jobId;
  item.querySelector(".photo").href = `#job-${run.jobId}`;
  showPreview(item.querySelector("img"), `/jobs/${run.jobId}/preview?size=400`,
              `Foto ${run.file}, zum Auftrag ${run.jobId.slice(0, 8)}`, "Keine Vorschau.");
  item.querySelector(".label").textContent = [run.specimen, itemLabel(run.itemId)].filter(Boolean).join(" · ") || run.file;
  item.querySelector(".when").textContent = runTimes(run);
  item.querySelector(".steps").textContent = runSteps(run);
  const error = item.querySelector(".error");
  error.textContent = [run.status === "failed" && run.error, refusedText(run.jobId)].filter(Boolean).join("\n");
  error.hidden = !error.textContent;
  const links = [[run.prUrl, `Übernahme-PR #${run.pr}`], [run.publishUrl, "Veröffentlichung"],
                 [run.aliasRunUrl, "Kurzlink-Prüfung"], [run.aliasPrUrl, `Kurzlink-PR #${run.aliasPr}`],
                 [run.shortUrl, `Kurzlink ${run.alias}`]].filter(([href]) => href);
  item.querySelector(".links").replaceChildren(...links.map(([href, text]) => link(href, text)));
  const retry = item.querySelector(".retry");
  retry.hidden = run.status !== "failed" || !state.runner;
  retry.onclick = () => retryRun(run.jobId, retry);
  return item;
}

// a stopped nightly batch shows once: one cause, one retry for all, its jobs folded in below (#679)
function batchItem(runs) {
  const [first] = runs;
  const item = document.createElement("li");
  item.className = "run batch";
  item.dataset.batch = first.batch;
  const verified = runs.filter((run) => (run.done || []).includes("alias")).length;
  const facts = [`Nachtlauf mit ${runs.length} Aufträgen`, `angehalten bei ${stepName(first.step)}`];
  if (verified) facts.push(`${verified === 1 ? "1 Kurzlink" : `${verified} Kurzlinks`} schon bestätigt`);
  const paragraph = (className, text) => Object.assign(document.createElement("p"), {className, textContent: text});
  const retry = Object.assign(document.createElement("button"), {type: "button", className: "retry primary",
                                                                  textContent: "Erneut versuchen", hidden: !state.runner});
  retry.onclick = () => retryRun(first.jobId, retry);
  const members = document.createElement("ul");
  members.className = "jobs runs";
  members.append(...runs.map((run) => {
    const member = runItem(run);
    member.querySelector(".retry").hidden = true;
    member.querySelector(".error").hidden = run.error === first.error;
    return member;
  }));
  const details = document.createElement("details");
  details.append(Object.assign(document.createElement("summary"), {textContent: "Aufträge anzeigen"}), members);
  const body = document.createElement("div");
  body.className = "body";
  body.append(paragraph("label", facts.join(" · ")), paragraph("error", [first.error, refusedText(first.jobId)].filter(Boolean).join("\n")),
              paragraph("hint", "„Erneut versuchen“ setzt den ganzen Nachtlauf fort; Bestätigtes bleibt erhalten."),
              Object.assign(document.createElement("div"), {className: "actions"}), details);
  body.querySelector(".actions").append(retry);
  item.append(body);
  return item;
}

// failed runs, a batch's members gathered where its first one stands; a batch's excluded photo is its own
function failedItems(runs) {
  const batches = new Map();
  const order = [];
  for (const run of runs) {
    const key = run.batch && !run.batchExcluded ? run.batch : null;
    if (key && batches.has(key)) { batches.get(key).push(run); continue; }
    if (key) batches.set(key, [run]);
    order.push(key ? batches.get(key) : [run]);
  }
  return order.map((group) => group.length > 1 ? batchItem(group) : runItem(group[0]));
}

async function retryRun(jobId, button) {
  button.disabled = true;  // one click queues the run once; the server refuses a second start anyway
  try {
    await call(`/jobs/${jobId}/intake`, {method: "POST"});
    delete state.refused[jobId];
  } catch (error) {
    state.refused[jobId] = error.message;  // e.g. the corners need approving again: shown at the run
  }
  await Promise.all([showRuns(), showJobs()]);
}

function nightText(night) {
  if (!night) return "Die nächtliche Runde ist noch nicht gelaufen.";
  const count = night.jobs.length;
  return `Letzte nächtliche Runde: ${when(night.at)}, ${count === 1 ? "1 Auftrag" : `${count} Aufträge`} gestartet.`;
}

async function showRuns(reading = call("/runs")) {
  try {
    const reply = await reading;
    state.runner = reply.runner;
    const shown = Object.fromEntries(Object.entries(RUN_GROUPS).map(([id, states]) => {
      const runs = reply.runs.filter((run) => states.includes(run.status));
      return [id, id === "runs-failed" ? failedItems(runs) : runs.map(runItem)];
    }));
    for (const [id, items] of Object.entries(shown)) field(id).replaceChildren(...items);
    showCount("count-laeufe", shown["runs-active"].length + shown["runs-failed"].length);  // a batch counts once
    field("runs-night").textContent = reply.runner ? nightText(reply.night) : "";
    field("runs-status").textContent = reply.runner ? "" :
      "Die Übernahme ist hier nicht eingerichtet: Ohne ihren Zugang startet kein Lauf, auch nachts nicht.";
    clearTimeout(state.followRuns);
    if (reply.runs.some((run) => RUN_GROUPS["runs-active"].includes(run.status))) state.followRuns = setTimeout(showRuns, 15000);
  } catch (error) {
    field("runs-status").textContent = error.message || "Die Läufe konnten nicht geladen werden.";
  }
}

// The list each tab shows; the visible tab's is asked for first (#1477).
const TAB_LISTS = {fotos: "jobs", laeufe: "runs", papierkorb: "trash"};

// A read that is shown later: its failure is reported where it is shown, not as an unhandled rejection.
function early(path) {
  const reading = call(path);
  reading.catch(() => {});
  return reading;
}

/* "14:10", "gestern, 14:10" or "27. Dez., 14:10", in the reader's own time zone */
function sinceWhen(iso) {
  const at = new Date(iso);
  const time = new Intl.DateTimeFormat("de-DE", {timeStyle: "short"}).format(at);
  const midnight = new Date();
  const days = Math.round((midnight.setHours(0, 0, 0, 0) - new Date(at).setHours(0, 0, 0, 0)) / 86400000);
  if (days === 0) return time;
  return `${days === 1 ? "gestern" : new Intl.DateTimeFormat("de-DE", {day: "numeric", month: "short"}).format(at)}, ${time}`;
}

/* The sync warnings a loaded page carries, moved into the live region (#1799). Unchanged ones stay, so that a
   screen reader does not read them again. */
function showSyncNews(page) {
  const news = page.getElementById("sync-news").content.cloneNode(true);
  for (const time of news.querySelectorAll("time")) time.textContent = sinceWhen(time.dateTime);
  const lines = [...news.children], alert = field("sync-alert");
  if (lines.map((line) => line.textContent).join() !== [...alert.children].map((line) => line.textContent).join()) {
    alert.replaceChildren(...lines);
  }
}

/* Back on a page left open: its warnings and its version line as they are now, from the page itself, so that only
   the template words them. Without an answer the last known state stays. */
async function refreshVersion() {
  const answer = await fetch("/").catch(() => null);
  if (!answer?.ok) return;
  const page = new DOMParser().parseFromString(await answer.text(), "text/html");
  showSyncNews(page);
  field("version").replaceChildren(...page.getElementById("version").childNodes);
}

async function refresh() {
  const visible = tabName(TABS.find((tab) => tab.getAttribute("aria-selected") === "true") || TABS[0]);
  const first = TAB_LISTS[visible];
  const reading = first && early(`/${first}`);  // the visible tab's list is read first (#1477)
  const posts = visible === "posts" ? showPosts() : null;
  const overview = showOverview();
  const lists = {jobs: showJobs, runs: showRuns, trash: showTrash};
  if (first) {
    if (first !== "trash") await overview;  // jobs and runs name printings by the overview's labels
    await lists[first](reading);
  }
  // the other tabs are read once the visible one shows: on one server they would only slow it down
  await overview;
  await Promise.all([posts || showPosts(),
    ...Object.entries(lists).filter(([list]) => list !== first).map(([, show]) => show())]);
}

field("stage").append(...STAGE_ORDER.map((stage) => Object.assign(document.createElement("option"), {value: stage, textContent: STAGE_NAMES[stage]})));
field("upload").addEventListener("submit", upload);
field("photos").addEventListener("change", showChosen);
for (const tab of TABS) {
  tab.addEventListener("click", () => { location.hash = tabName(tab); });
  tab.addEventListener("keydown", onTabKey);
}
window.addEventListener("hashchange", follow);
follow();
field("job-view").addEventListener("change", () => showJobs());
field("post-view").addEventListener("change", showPosts);
field("post-prev").onclick = () => movePost(-1);
field("post-next").onclick = () => movePost(1);
document.addEventListener("keydown", onPostKey);
showSyncNews(document);
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && refreshVersion());
field("month-prev").onclick = () => movePostMonth(-1);
field("month-next").onclick = () => movePostMonth(1);
field("month-today").onclick = () => {
  postPlanner.month = postDay(new Date()).slice(0, 7);
  postPlanner.day = null;
  showPlanned(postPlanner.posts.filter(pendingOrder).sort(byDue));
};
field("agenda-all").onclick = () => {
  postPlanner.day = null;
  showPlanned(postPlanner.posts.filter(pendingOrder).sort(byDue));
  field("month-today").focus();
};
for (const id of ["view", "stage", "search"]) field(id).addEventListener("input", showRows);
field("group-by").addEventListener("change", showStats);
// a link to one job (#job-...) or post (#post-...) can only open it once the lists are there
refresh().then(() => /^#(job|post)-/.test(location.hash) && follow());
