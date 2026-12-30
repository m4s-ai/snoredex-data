<!-- doc: role=private photo inbox for owner phone uploads (#626, #639, #641, #646); stage=task -->

# Private Snoredex photo inbox

The owner's own photos go in here from the phone, as the iPhone's DNG (ProRAW) or as JPEG. Images
found elsewhere go through the regular specimen intake, never through this inbox. The inbox runs in
the home network only and has no access code (owner decision, 2026-11-23). Each step below happens
in one tab at the bottom of the phone screen. [How the inbox works](OPERATIONS.md#how-the-inbox-works)
explains each step's rules; [Operations](OPERATIONS.md) covers installation, the API, backup,
recovery, nightly runs and tests; the [publishing guide](PUBLISHING.md) covers photo packages and
short links. The page's look follows the project's [style guide](../../STYLEGUIDE.md).

## Upload and identify a photo

1. **Hochladen:** pick any number of photos. They upload one by one with a result per file; a bad
   file does not stop the rest. The same photo uploaded again is the same job. If the connection is
   lost or stays silent for a minute, the photos that did not arrive stay selected: tap **Erneut
   versuchen**.
2. **Fotos:** open the photo and choose its exact printing from the catalogue. The label names what
   tells variants apart (foil pattern, markings, size, distribution). Add a SPEC number or a short
   note if useful, then **Speichern**.
3. An agent may have suggested printings ("Von <Agent> vorgeschlagen"), each shown with its
   picture right under the photo, above the fields. Tapping one saves that printing, with the SPEC
   number and note as typed, and scrolls to the next photo that waits for a suggestion. Nothing is
   prefilled, so **Speichern** alone never assigns a suggestion.

A description can be corrected at any time; the photo itself never changes. When the page says the
photo was described differently in the meantime, reload it and edit again.

## Approve the card corners

When an agent has suggested corners, the **Fotos** tab offers **Kartenrahmen nacheinander prüfen**
above the list; **Groß prüfen** under a photo starts there. Each photo fills the screen, without
scrolling:

- The four quarters show the four corners, magnified and brightened. The line must lie on the card's
  edge. If it does not, push the photo in that quarter until it does.
- **Freigeben** approves the frame and shows the next photo. A number that does not match, or a
  printing that already shows a photo of yours, is asked first, right there.
- **Titelbild** shows the post's title image, **Überspringen** leaves the photo for later.

Under each photo the small title image stays, with **Ecken freigeben** for one tap and **Ecken
anpassen** for the editor on the whole photo:

1. On a photo with a printing, tap **Ecken festlegen** (or **Ecken anpassen**). The frame starts from
   an agent's or the inbox's suggestion, or from the middle.
2. Drag the four handles onto the card's corners (a loupe shows the corner under your thumb). The
   preview shows the post's title image those corners make. On the phone the photo fits the screen
   and the approval buttons stay in view.
3. Tap **Ecken freigeben**. Choosing another printing later drops this approval.

After approval the inbox reads the collector number from the card:

| What the photo shows | Meaning | What to do |
|---|---|---|
| a number that contradicts the printing | the printing may be wrong | correct the printing, or tap **Zuordnung stimmt trotzdem** |
| unreadable, or no number check available | nothing is known | nothing; intake goes on |
| **Doppelt** with an earlier photo | the printing already shows one of your photos | open **Alt und neu vergleichen** and choose **Altes behalten** or **Neues nehmen**; a planned post then goes out with the new photo at the same time |

The number check is a guard, never evidence. Replacing an old photo waits while that photo's post is
planned or under way; cancel the post in **Posts** first.

## Restore or delete a photo

Photos that are not filed yet can go to **Papierkorb** after a confirmation. From there a photo can
be restored, or deleted for good after a second confirmation; after 30 days it is deleted on its
own. A filed photo cannot be deleted here, because it is already in the public photo archive. While
the catalogue cannot be read, the inbox deletes nothing.

## Track a printing through the inbox

**Übersicht** shows, per printing, how far its own photo got: no own photo, uploaded and assigned,
filed, online, ready for Instagram, posted. Filter by stage, search, or read the counts by language
or set.

"Online" comes from the published site. While the site cannot be read, that status is shown as
unknown, not as missing, until a refresh succeeds.

## Prepare and publish a post

1. **Posts:** open a printing's draft (**Entwurf öffnen**). Check the image, caption, alt text and
   the open points listed before posting.
2. Choose the SnoreDex accounts (Instagram, Facebook, Threads; all preselected) and a day and time.
   The form suggests today, or the day after the last planned post, at 20:00; it never
   schedules on its own.
3. **Jetzt posten** posts after a confirmation; **Einplanen** posts at the chosen time.

Only your click posts. **Neues nehmen** in the comparison carries a planned post over to the new photo; if its
time passes before that photo is filed, the post waits for you. The order freezes the draft you saw; a draft that changed since the page
loaded is refused, so reload and check it again.

| State | Meaning |
|---|---|
| eingeplant / wird gesendet | waiting for its time, or sending now; a planned post can be taken back until it goes |
| Teilweise veröffentlicht | at least one account published, others still to go; it stays under **Offen** |
| gepostet | every selected account published |
| failed account | the reason is shown; send it again as a new attempt |
| held account | the photo moved to another printing after the first send; the post needs a fresh approval |

While the catalogue cannot be read, no account is sent. A post that was already sent cannot be taken
back here.

## Record published links

Nothing to do when the intake runner is on: after a post is published, its links are recorded in the
catalogue on their own and appear with the next nightly deployment. Without the runner an agent
records them in a data PR. [Recording published links](OPERATIONS.md#recording-published-links)
explains the run and the manual fallback.
