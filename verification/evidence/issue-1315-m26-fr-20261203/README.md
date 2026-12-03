<!-- doc: role=field-level evidence and intake decisions for the French M26 printing; stage=evidence -->
# French M26 Ronflex 014/015 — issue #1315

Task: [#1315](https://github.com/m4s-ai/snoredex-data/issues/1315), with language follow-up tracked in
[#584](https://github.com/m4s-ai/snoredex-data/issues/584). The owner requested intake on 2026-12-03
and explicitly determined non-holo from the seller photograph. This packet records that determination
separately from visible identity and secondary release context.

## Accepted fields

The retained seller photograph identifies **Ronflex**, the French attacks **Manger d’Abord** and
**Gros Impact**, 160 HP, printed **M26 FR 014/015**, regulation H and copyright 2026. The complete
face prints the artist credit **Souichirou Gunjima** and has no printed rarity symbol. The specimen
records its own observations. Seller location is provenance, not a separate Québec edition.

Language, printed code and card identity use `seller-listing-photo` (tier 2). The finish uses the
owner’s explicit determination of that photograph: `owner-attestation` (tier 2), with
`finishVerificationStatus: owner-attested` and specimen `ownerAttestedFields: ["finish"]`.
It is a third-party seller photograph; the collection owner neither holds nor photographed this
copy on the available evidence. The finish list remains `positive-evidence-only`.

New stored catalogue item: `item-95ea662a-0e54-54c2-aaf7-4df21cad2879`.
Source-first key: `WEST:M26 FR:014/015:base`.
Photograph and register reference: `SPEC-1286`.

## Sources and decisions

- [Seller listing](https://www.cafr.ebay.ca/itm/137932181448) and its
  [original image](https://i.ebayimg.com/images/g/PUYAAeSw8l9q-Tj1/s-l1600.jpg).
  The immutable original belongs in the separate photo repository; provenance, hash and crop
  preparation are recorded by this intake, not replaced with the mutable listing link.
- [Pokémon-France set page](https://www.pokemon-france.com/tcg-extension/collection-mcdonalds-2026/)
  supplies the source-native set name `Collection McDonald’s 2026`, the French Ronflex row and
  secondary non-holo context. It is an independent fan source, registered at tier 3. Its page says
  the finish rows derive from early collector observations, not an official publisher finish list.
- `pokemon-france-observation.json` captures the relevant row, retrieval date, page hash and limits.
- `owner-determination.json` records the owner’s task-chat statement and its field-specific scope.
- `catalogue-decisions.json` maps the new set source and records the integration decisions.

## Release date remains unresolved

The secondary page positively dates the **France** rollout to 2026-11-24. It does not establish
the earliest availability of the French-language edition across France and French-speaking Canada.
The French catalogue edition therefore has no asserted release date or release event yet. The
English Canadian start of 2026-11-03 is not transferred. This is a source gap, never evidence that
the French edition was unavailable in Canada or before the documented France event.

No legacy Cardmarket claim, existing catalogue identity, owner adjudication or finish-list closure
is changed. The new image is not attributed to the owner and receives no owner-social row.
