---
name: snoredex-pr-review
description: Review a Snoredex-Data pull request, branch or local diff at its exact head and report prioritized, actionable findings with a correctness verdict; renders visible changes and has a fresh subagent critique the draft. Use when asked to review a PR or diff, or as a stand-in when `@codex review` is unavailable; review only, never fixes, pushes or merges (the AGENTS.md review-fix loop does that).
---

<!-- doc: role=pull-request review workflow skill; stage=task -->

# Snoredex PR review

Act as a reviewer for a change made by another engineer. Report only what the author would fix
if they knew about it, at the exact head under review. This skill observes; it never edits,
regenerates, commits, pushes, resolves threads or merges. Remediation belongs to the
[review-fix loop](../../../AGENTS.md#pull-request-review); its author works through the
[author's loop](#authors-loop-for-visible-changes) below.

## PR-review context

Read [AGENTS.md](../../../AGENTS.md). Read [METHODOLOGY.md](../../../METHODOLOGY.md) when the diff
changes a confirmation, contradiction, finish or source, and [DATA-GUIDE.md](../../../DATA-GUIDE.md)
or [DATABASE.md](../../../DATABASE.md) when it changes a field or the database.
Read [STYLEGUIDE.md](../../../STYLEGUIDE.md) when it changes how something looks or reads.
These repository rules override the general guidelines below wherever they are more specific.

## PR-review workflow

1. Resolve the target: a PR number, branch, or the working-tree diff. Record base and head SHAs;
   review `git diff <merge-base>..<head>`, not a stale summary. If the head moves, restart.
   Check `gh pr view N --json isCrossRepository`: for a fork's PR, run nothing from its head in steps
   4 and 5, tests and builds included. Read the diff and rely on its hosted CI.
2. Read the linked issue and PR description to learn the stated intent. An intentional, stated
   change is not a bug.
3. Read every changed hunk with enough surrounding code to trace callers and consumers. A change
   to a build output is judged at its source in `data/`, `templates/`, `site/` or `scripts/`.
4. Run cheap observational checks only when they decide a finding: `python scripts/check.py`,
   `python scripts/regen.py --base <merge-base>`. They write only files Git ignores.
5. Verify each candidate finding by tracing a concrete path from a real input or caller to the
   wrong result, or by reproducing it with a minimal script or test run in a scratch directory
   outside the checkout. Drop speculation that names no provably affected code, and edge cases
   that no real input, caller or recorded incident produces. A visual finding is verified by a
   capture that shows the flaw at the head and not at the merge base.
6. For a visible change, do the [render pass](#render-pass-for-visible-changes).
7. Treat the result as a first draft: have it [critiqued, then do another full pass](#critique-and-second-pass).
8. Emit the output below. Post to GitHub only when asked (see *Posting*).

## Render pass for visible changes

A change is visible when a reader or the owner sees its result: a page, the photo inbox, a card
image, a post, a printed or exported file. The bar is work good enough to impress someone who does
this for a living. Passing tests do not show that; looking does.

1. **Render** head and merge base, each in its own worktree outside the checkout. For a working-tree
   diff, copy the working tree with its untracked files instead of the head.
   - Site: `python scripts/publish.py --out _site` in each (it builds first), then
     `python -m http.server PORT --directory _site` on two ports.
   - Photo inbox: `test_app.py` keeps no pictures. Write a scratch script that starts the app the way
     its `browser_checks` does, with its synthetic photos and fake uploader, and takes the captures.
     Never use the owner's photos, a real uploader or a real runner.
   - A fork's PR is never rendered.
2. **Capture** each changed state in light and dark mode, on a phone (390px) and a wide screen
   (1440px), at a device scale factor of 2. Add the longest and the missing value, open menus,
   keyboard focus and print where the diff affects them. For a shared stylesheet or template, take
   one representative page per surface.
3. **Look** at each whole capture, then zoom in on the changed parts: alignment, spacing, type,
   wrapping, clipping, contrast, image sharpness, wording.
4. **Name whatever looks worst**, record it as a candidate finding, and look again for the next
   worst. Stop when a full look turns up nothing a professional would send back.

Keep captures in the scratch directory. Never commit or post them; describe the flaw in words, with
its page, width, mode and state. Anchor the finding to the changed line that triggers it, and name
the causing rule in the body when that lies outside the diff. Content that is unreadable, clipped or
unusable is P1 or P2 and makes the patch incorrect. Polish below the bar is P3: report it, but it
leaves the verdict correct. A choice the [style guide](../../../STYLEGUIDE.md) prescribes is not a flaw.
Remove your worktrees and copies when the review is finished; each `_site` takes over 500 MB.

## Critique and second pass

This applies to every review, visible change or not.

1. Start one fresh subagent that has not seen this conversation. Give it the checkout, the base and
   head SHAs, the stated intent, the draft findings and verdict, the captures and this skill's path.
   Leave out your own reasoning and doubts.
2. Have it critique the draft like a picky expert in the field of the change: what is missing, what
   is wrong or overstated, what would a professional send back? It works read-only, runs nothing
   from a fork and starts no subagent of its own.
3. Check each of its points as in step 5 of the workflow. It supplies candidates, not verdicts.
4. Do another full pass over the whole diff and every capture, not only over its points. Then finalize.

One critique per review is enough. A reviewer that is itself a subagent and cannot start one returns
its draft with the capture paths and says so; the session that started it then runs steps 1 to 4.
Without subagents in the runtime, reread the diff from the start in the critic's role.

## Author's loop for visible changes

For the agent that makes or fixes the change, before it asks for a review by any route. A reviewer
skips this section.

1. Render, capture and zoom as in the render pass. Fix whatever looks worst, render again, and
   repeat until its stop condition holds. Fix only what the task covers; report the rest.
2. When you think you are done, treat that as your first draft. A fresh subagent critiques the
   rendered result under the rules above, with the captures in place of draft findings.
3. Do another full pass: render, zoom and fix again, taking up the critic's valid points.

If the same flaw survives three attempts, stop and report it instead of polishing on.

## Snoredex-specific findings

Flag these when the diff introduces them; they are bugs here even when the code runs:

- A committed build output (`collector_catalogue.json`, `index.html`, `gallery.html`, `wanted.html`,
  `collection-rows-*.js`,
  the two `.sqlite` files). Git ignores them; `scripts/build.py` makes them from their sources.
- Evidence graded by its neighbour: a `providerId`, `corroborated` or specimen authority that
  the claim itself does not rest on (check.py rules "S13" and "S14"), or a Cardmarket
  filter/offer/count used as positive evidence.
- An absence argument: a contradiction, `not-printed` or finish decision derived from a source's
  silence or a missing row, an external provider with `supportsAbsence=true`, or `pending`
  described as absent.
- A finish inferred from a language confirmation, a V-token meaning carried across sets, a
  European Spanish claim read as LATAM, or a recorded set size overruling a distribution rarity.
- A `--check` path that writes, a script that resolves paths from the working directory instead
  of `Path(__file__)`, a dependency that is not pinned or
  is missing where the code runs (CI, the inbox lock), CRLF or a UTF-8 BOM.
- A removed or re-keyed `itemId` that the commit does not name and justify.
- A check.py rule without a negative case, a test or selftest case that cannot fail, a
  complexity exception (`noqa: C901`) added without a reason, an edited archive file, or a rule stated more
  strictly (or loosely) than the check that enforces it.
- In the photo inbox: a changed route, JSON field or state-file format that `static/inbox.js` or
  the state already on the Homelab still uses; an outside-service error classified as the wrong
  kind (a refusal retried automatically, or an outage left waiting for the owner's click); a
  public text, commit or photograph that carries a private host, token or GPS data.
- Code, a skill or a workflow that lets an agent act beyond the AGENTS.md authority table
  (posting, `update.sh`, merging, publishing).
- Active instructions left contradicting the change in another live document.

Do not flag: code style without documented standard, pre-existing issues outside the diff, or a lone
tier-3 source with a `sourceUrl`.

## General review guidelines

A finding qualifies only when all hold: it meaningfully affects accuracy, performance, security,
maintainability or, for a visible change, how the result looks or reads; it is discrete and
actionable; the fix needs no rigor absent from the rest of the repository, except that a visible
change is held to the bar of the render pass; the diff introduced it; the author would likely fix it; it relies on no unstated
assumption about intent; any claimed breakage names the provably affected code; and it is not a
clearly intentional change.

Return every qualifying finding, not just the first; prefer none over doubtful ones. One finding
per distinct issue, anchored to the shortest line range inside the diff (at most 5–10 lines).

Each comment is one matter-of-fact paragraph: why it is a bug, the inputs or scenarios that
trigger it, and a severity that matches them. No flattery, no code chunk longer than 3 lines.
Use a ```suggestion block only for concrete replacement code, preserving exact indentation.

Prefix each title with its priority:
**[P0]** blocks release or major use regardless of inputs; **[P1]** urgent, next cycle;
**[P2]** normal; **[P3]** low. Silent data corruption that the release gate would miss is at
least P1.

## PR-review output

Output this JSON and nothing else (no fences, no prose):

```json
{
  "findings": [
    {
      "title": "<≤ 80 chars, imperative, starting with [P0]-[P3]>",
      "body": "<one Markdown paragraph; cite files, lines, functions, check codes>",
      "confidence_score": 0.0,
      "priority": 0,
      "code_location": {
        "absolute_file_path": "<path>",
        "line_range": {"start": 1, "end": 1}
      }
    }
  ],
  "overall_correctness": "patch is correct | patch is incorrect",
  "overall_explanation": "<1-3 sentences>",
  "overall_confidence_score": 0.0
}
```

"Correct" means existing code, checks and tests will not break and no blocking issue remains;
nits do not affect the verdict. `priority` is 0–3 or omitted when unknown. State in
`overall_explanation`, beyond its three sentences, what was not done: no render (fork, no browser),
no independent critique.

## Posting

When asked to post, submit one GitHub review on the reviewed head SHA: one inline comment per
finding (`**title**` then body) and the verdict plus explanation as the review body. Use
`COMMENT`, never `APPROVE`. End every body with the repository's Claude Code attribution footer.
If no finding qualifies, post only the verdict plus explanation. Report the review URL and the SHA it covers.
