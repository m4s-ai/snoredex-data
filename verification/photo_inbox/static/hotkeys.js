"use strict";

// One key per button (owner, 2026-12-24): `data-key` names it, the style sheet shows it where a keyboard is
// likely. A key presses the visible button of the open dialog, else of the photos tab.

const EDITABLE = 'input, textarea, select, [contenteditable]';

function keyScope() {
  const dialog = [...document.querySelectorAll("dialog[open]")].pop();  // the overview lies over the others
  return dialog || (field("panel-fotos").hidden ? null : field("panel-fotos"));
}

// opens over any tab or dialog and closes again; what lies below stays as it was
function toggleHotkeys() {
  const overview = field("hotkeys");
  if (overview.open) return overview.close();
  overview.showModal();
  overview.focus();
}

function onHotkey(event) {
  if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.target.closest(EDITABLE)) return;
  if (event.key === "?") {
    event.preventDefault();
    return toggleHotkeys();
  }
  if (event.key === "Enter" && event.target.closest("button, a, summary")) return;  // the focused control's own key
  const scope = keyScope();
  const key = event.key.toLowerCase();
  const target = scope && [...scope.querySelectorAll("[data-key]")].find((entry) =>
    entry.dataset.key.toLowerCase() === key && !entry.disabled && entry.getClientRects().length);
  if (!target) return;
  event.preventDefault();
  if (target.matches("button")) target.click();
  else target.focus();  // a corner: the arrow keys move it
}

document.addEventListener("keydown", onHotkey);
field("hotkeys-open").onclick = toggleHotkeys;
field("hotkeys-close").onclick = toggleHotkeys;
// after a click or a tap the dialog has the focus again: Enter approves, it does not press the last button twice
document.querySelectorAll("dialog.full").forEach((dialog) => dialog.addEventListener("click", (event) => {
  if (event.detail && event.target.closest("[data-key]") && dialog.open) dialog.focus();
}));
