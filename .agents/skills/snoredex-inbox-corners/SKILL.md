---
name: snoredex-inbox-corners
description: Suggest card corners for owner photos waiting in the photo inbox, from the agent app with its own vision and no API key: fetch the waiting photos, read each card's four corners off a grid, and submit them for the owner to approve. Use when the owner says "Ecken vorschlagen", "Ecken setzen" or asks to frame the inbox photos; not for approving corners, which stays the owner's.
---

<!-- doc: role=agent corner suggestions for the photo inbox; stage=task -->

# Snoredex inbox corners

The owner decided on 28.11.2026 (#710, #662) that an agent working from its app suggests the card
corners in the photo inbox: Claude, or ChatGPT/Codex. There is no API key in the Homelab and no
trained model. OpenCV's own suggestion fails on the stand photos; the inbox snaps each side of the
agent's frame to the card's edge, searching only within 7 % of the card width of each side
([inbox operations](../../../verification/photo_inbox/OPERATIONS.md), *Agent corners*), so the reading must
already be close. Approval stays the owner's: a suggestion never files, posts or approves anything.

## Before you start

- The inbox is in the owner's home network on port 8765. Ask the owner for the address if
  `SNOREDEX_INBOX` is not set. Never write it into the repository, an issue or a PR.
- The inbox must run a version with `POST /jobs/<id>/corners/agent`. If `submit` answers 404 or
  405, the inbox needs its update (owner or Hermes, `update.sh`). Do not run it yourself.
- Run from the repository root with Python 3.11 and Pillow
  (`verification/photo_inbox/requirements.txt`).

## Procedure

1. Fetch the waiting photos into a scratch folder outside the repository:

   ```console
   python verification/photo_inbox/agent_corners.py pending --out <scratch>/corners
   ```

   This saves `<job>.png` for every photo whose intake waits for corners and that has no agent
   frame yet. Lines are drawn every 5 %, and labels every 10 %, of width (top) and height (left).
2. Open each image and read the **card's** four outer corners, not the stand, sleeve or artwork
   frame. Go clockwise from top left, as per cent of width and height, to one decimal where the
   grid allows. Read every corner off the lines next to it. Do not assume a straight rectangle:
   the card is often tilted or seen at an angle.
3. Submit each card, naming yourself as the owner should see it:

   ```console
   python verification/photo_inbox/agent_corners.py submit <job> --by Claude X1 Y1 X2 Y2 X3 Y3 X4 Y4
   ```

   A 400 names the rule the frame broke (four corners in the photo, clockwise, a portrait card at
   least 600 px wide). Read the corners again rather than forcing them. Submitting again replaces
   your earlier frame.
4. Draw the corners `submit` prints (pixels of the upright photo) on the photo and check them. On a
   dark or holo border the snap often takes the border's inner edge, which cuts the card. Then read the
   outer corners again, check your own frame on the photo, and send it with `--exact`, which keeps it
   as sent:

   ```console
   python verification/photo_inbox/agent_corners.py submit <job> --by Claude --exact X1 Y1 X2 Y2 X3 Y3 X4 Y4
   ```

   If `submit` says the inbox needs its update, stop there and tell the owner.
5. Skip a photo you cannot frame with confidence: several cards, a card cut off at the edge, or a
   card hidden by glare. List those for the owner, with the reason, instead of guessing.
6. Report to the owner how many photos were framed and which were skipped and why. In the inbox the
   owner checks each frame on its title image and approves it in one tap, or opens the editor to drag it.

## Boundaries

- Corners only. The printing suggestion ([snoredex-inbox-items](../snoredex-inbox-items/SKILL.md)),
  the printing assignment, the number check, intake, posting and permalinks have their own flows
  and are untouched.
- Never call `POST /jobs/<id>/corners`. That is the owner's approval.
- The photos are the owner's private originals. Keep the scratch folder out of every repository and
  out of any upload, and delete it when done.
