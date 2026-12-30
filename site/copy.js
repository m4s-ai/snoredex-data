"use strict";

// "Copy card details" (#1792): the text stands on the page and can be selected by hand; this only saves the work.
for (const button of document.querySelectorAll("[data-copy]")) {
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
