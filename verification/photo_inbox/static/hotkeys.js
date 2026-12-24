"use strict";

// One key per button (owner, 2026-12-24): `data-key` names it, the style sheet shows it where a keyboard is
// likely. A key presses the visible button of the open dialog, else of the photos tab.

const EDITABLE = 'input, textarea, select, [contenteditable]';

function keyScope() {
  const dialog = document.querySelector("dialog[open]");
  return dialog || (field("panel-fotos").hidden ? null : field("panel-fotos"));
}

function onHotkey(event) {
  if (event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.target.closest(EDITABLE)) return;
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
// after a click or a tap the dialog has the focus again: Enter approves, it does not press the last button twice
document.querySelectorAll("dialog.full").forEach((dialog) => dialog.addEventListener("click", (event) => {
  if (event.detail && event.target.closest("[data-key]") && dialog.open) dialog.focus();
}));
