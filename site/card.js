"use strict";

// The page is complete without this script (#1748). It points the back link at the view the
// reader came from and shows the copy buttons (#1794).
const siteRoot = new URL(".", document.querySelector("#back-to-collection").href).href;
const cameFrom = collectionReturnURL(document.referrer, siteRoot);
const remembered = collectionReturnURL(rememberedCollection(), siteRoot);
const withoutHash = (url) => url?.split("#")[0];

// A new tab has no memory of its own; its referrer still names the filtered view, without the fragment.
const target = cameFrom && withoutHash(remembered) !== cameFrom ? `${cameFrom}#collection` : remembered;
const internal = document.referrer.startsWith(siteRoot);
if (target && internal) {
  rememberCollection(target);
  document.querySelector("#back-to-collection").href = target;
}

// Copying needs a secure page; without one the buttons stay hidden, because the text stands beside them anyway.
const copyButtons = navigator.clipboard ? document.querySelectorAll("button[data-copy]") : [];
const copyStatus = document.createElement("p");
copyStatus.className = "sep";
copyStatus.setAttribute("role", "status");
if (copyButtons.length) document.body.append(copyStatus);

async function copyText(button) {
  let result = "Copied";
  try {
    await navigator.clipboard.writeText(button.dataset.copy);
  } catch {
    result = "Not copied";
  }
  button.textContent = result;
  copyStatus.textContent = `${result}: ${button.dataset.copy}`;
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
