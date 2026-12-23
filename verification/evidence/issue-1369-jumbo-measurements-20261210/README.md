<!-- doc: role=jumbo card measurements for the proxy print series; stage=reference -->
# Jumbo card measurements (#1369, 2026-12-10)

Dimensions are width × height in millimetres of the bare card. The owner measured these cards on
2026-12-10 and supplied four ruler photographs in the session. The photographs stay with the owner.
Their SHA-256 hashes are listed below.

| Printing | Item | Width × height | Measurement |
|---|---|---:|---|
| PRE 076/131, German, with set stamp | `item-103c5d1c-2b05-51c3-92e6-848d45f96b86` | **134 × 188** | Read by the owner directly from a ruler laid against the card's edges. |
| SM05, German, Black Star Promo | `item-3d044199-4ab7-5152-b440-a816c2c8d6a1` | **144 × 201** (±2) | Read by Claude from the owner's ruler photographs, one along each edge. The card was inside a sleeve; the card edge was read, not the sleeve edge. The archived Portuguese ruler photo (SPEC-0656) shows about 200 mm of height. |

The photographs, by SHA-256:

- PRE 076 width: `d21f95d780c4a9f24d3a8a7880da90f82b1562d0a6e1d005b52343223f56f80e`
- PRE 076 height: `05d5b8c18056bfb92955ae5db20d30b97fb2d91ec6060453d483c769762c40c2`
- SM05 height: `91923d0090b9bea73ce8dc6aeccc1b85732627c5065d8363fc924d25f5b23a32`
- SM05 width: `beb17b699f8981c74c65788cfb8c8de7de5b8bfabb4bd0db4510cc6c77ad7651`

## Use in the proxy print

- Each measured size applies to its whole product family: all six SM05 languages and all five
  PRE 076 languages. The languages come from the same product, but only the German card was
  measured.
- The SSH 141 and SSH 142 jumbos are unmeasured. They print at the PRE 076 size and are marked
  provisional (owner decision, 2026-12-23; until then the SM05 size).
- The owner has further jumbos on the way. Their measurements may adjust a family or split off a
  smaller size. Until then, the measurement of every printing other than these two German cards
  stays open in [#1369](https://github.com/m4s-ai/snoredex-data/issues/1369).
- The sizes live in `PROXY_SIZES` in `site/app.js`.
