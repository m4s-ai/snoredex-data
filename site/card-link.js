"use strict";

// card.html?item=…&return=… was the detail page's address until #1748; it now opens cards/<itemId>/.
const query = new URLSearchParams(location.search);
const item = query.get("item") || "";
const collection = collectionReturnURL(query.get("return"), new URL("./", location.href).href);

rememberCollection(collection);
if (collection) for (const link of /** @type {NodeListOf<HTMLAnchorElement>} */ (
  document.querySelectorAll("#menu-collection, #back-to-collection"))) link.href = collection;
if (/^item-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(item)) location.replace(cardDetailURL(item));
else document.querySelector("#card-status").textContent = "Printing not found.";
