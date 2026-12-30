"use strict";

// "Copy card details" (#1792): the text stands on the page and can be selected by hand; this only saves the work.
for (const button of /** @type {NodeListOf<HTMLElement>} */ (document.querySelectorAll("[data-copy]"))) {
  const text = document.getElementById(button.dataset.copy);
  const status = button.parentElement.querySelector("[role=status]");
  button.hidden = false;
  button.addEventListener("click", async () => {
    status.textContent = "";
    try {
      await navigator.clipboard.writeText(text.textContent);
      status.textContent = "Copied. Paste it into your message.";
    } catch { // The clipboard can be missing or refused.
      getSelection().selectAllChildren(text);
      status.textContent = "The text is selected. Copy it by hand.";
    }
  });
}

// A name or search term is copied from the button itself (#1794). Its words stand on the page as well, so
// where the clipboard is missing the button stays hidden.
const copyButtons = navigator.clipboard ? document.querySelectorAll("button[data-copy-text]") : [];
const copyStatus = document.createElement("p");
copyStatus.className = "sep";
copyStatus.setAttribute("role", "status");
if (copyButtons.length) document.body.append(copyStatus);

async function copyText(button) {
  let result = "Copied";
  try {
    await navigator.clipboard.writeText(button.dataset.copyText);
  } catch {
    result = "Not copied";
  }
  button.textContent = result;
  copyStatus.textContent = `${result}: ${button.dataset.copyText}`;
  clearTimeout(button.resetTimer);
  button.resetTimer = setTimeout(() => {
    button.textContent = button.dataset.label;
    copyStatus.textContent = "";
  }, 2000);
}

for (const button of copyButtons) {
  button.dataset.label = button.textContent;
  button.hidden = false;
  button.addEventListener("click", () => copyText(button));
}
