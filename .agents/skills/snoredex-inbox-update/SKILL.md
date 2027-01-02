---
name: snoredex-inbox-update
description: Hermes only, on the Homelab - bring the photo inbox to the newest inbox code on main with update.sh, safely, and report the result to the owner. Use when the owner says "Eingang updaten", "Inbox aktualisieren" or "update.sh", or names a merged PR to roll out. Repository agents (Claude, Codex) never run this; for them AGENTS.md reserves it to the owner or Hermes.
---

<!-- doc: role=Homelab inbox update skill for Hermes; stage=task -->

# Snoredex inbox update

The photo inbox runs as a Docker container on the Homelab, built from the snoredex-data checkout
that holds `apps/photo_inbox/docker/compose.yaml`. A merge that changes inbox code reaches
the running inbox only after `update.sh` rebuilds it
([inbox deployment](../../../apps/photo_inbox/OPERATIONS.md#container-on-the-homelab)). The
owner's word, "Update" or the like, is the instruction for one update. It covers only the steps below.

**Private details.** The inbox's address and the checkout's path come from your own Homelab notes.
Never write them, or any host name, IP, `.env` value or token, into the repository, an issue, a PR
or a commit; snoredex-data is public. Your report to the owner in your private chat may name them.

## 1. Is an update needed?

```sh
curl -fsS "$INBOX/version"                       # code.commit, code.source, codeChanged
git -C "$CHECKOUT" fetch -q origin
git -C "$CHECKOUT" rev-parse origin/main
case "$RUNNING" in ''|*[!0-9a-f]*) echo "kein Commit" ;; *) git -C "$CHECKOUT" diff --quiet "$RUNNING" origin/main -- \
  scripts apps/photo_inbox ':(glob)verification/*.py'; echo $? ;; esac
```

`$RUNNING` is `code.commit` from `/version`. If `sync.state` there is `stuck`, `silent` or `changed`, name it
to the owner with `sync.checkouts.*.cause` and `changedFiles`: `update.sh` pulls the same checkout and may
fail on it. `unknown`, or no `sync` at all, is normal before the first update that brings it (#1799).

- **Exit code 0:** the running image already has the newest inbox code. Tell the owner "Eingang ist
  aktuell" with the short commit and stop. A merge that changed only data needs no update; the inbox
  reads the synced catalogue by itself.
- **Exit code 1, or `code.commit` empty, or `code.source` not `image`:** an update is needed. Go on.
- **`kein Commit` while `code.commit` is set:** the inbox answered with something that is not a commit.
  Never pass it to git. Do not update; send the owner the answer.
- **Any other exit code while `code.commit` is set:** git could not compare, for example because the
  running commit is not in the checkout. Do not update; send the owner the error.

## 2. Is now a safe moment?

A restart cuts off a running intake run. The new container carries it on by itself, at most three restarts in
a row; after that it stops as "Unterbrochen durch einen Neustart" and needs another "Erneut versuchen" (A00,
#654). Still choose a quiet moment:

- Read `curl -fsS "$INBOX/jobs"`. If any job has `intake.run.status` `queued` or `running`, do not
  update. Tell the owner which job is running (first 12 characters of its id) and at which step, and
  wait for their word.
- The nightly round starts runs at 03:00 UTC. Between 02:55 and the end of that round's runs, wait.
- A batch that an outage stopped retries itself 15 minutes later; a restart
  starts those 15 minutes anew ([shared nightly round](../../../apps/photo_inbox/OPERATIONS.md#shared-nightly-round-679)). If a job's
  `intake.run.error` contains "Neuer Versuch automatisch", tell the owner and wait for
  their word.
- Posting needs no pause: the uploader keeps every send, and the inbox follows it again after a
  restart.

## 3. Update

```sh
cd "$CHECKOUT/apps/photo_inbox/docker"
sh update.sh
```

Where `$CHECKOUT/verification/photo_inbox/docker/.env` still exists, the inbox has not yet followed the
move to `apps/photo_inbox/` (2026-12-26). Then run this once instead; it moves only that file:

```sh
cd "$CHECKOUT"
git sparse-checkout add /apps/
git pull --ff-only
mv verification/photo_inbox/docker/.env apps/photo_inbox/docker/.env
sh apps/photo_inbox/docker/update.sh
```

`update.sh` pulls `main` fast-forward, rebuilds the images from that commit, restarts the containers whose
image content or settings changed (always `inbox`) and prints the commit in its short form.

If it fails, stop and send the owner its last lines:
- If the pull is not a fast-forward, the checkout has local changes or another branch. Never
  `reset`, `stash`, `checkout` or force anything.
- If the build fails, the old container keeps running.

Apart from that move, never touch `.env`, the secrets, `compose.yaml`, the data folder or the photo checkout. Never run
`docker compose down -v`, `docker system prune` or any other command that deletes images, volumes or
data.

## 4. Check

Within two minutes:
- `curl -fsS "$INBOX/version"` names in `code.commit` the full commit of
  `git -C "$CHECKOUT" rev-parse HEAD`, which `update.sh` printed in its short form.
- `code.source` is `image` and `codeChanged` is `false`. The page's foot then says `Code aktuell`.
- `tools.matches` is `true`: the image has the accepted tools (#681), and the foot says `Werkzeuge wie
  abgenommen`. When it is `false`, send the owner the lines under `tools.drift`; the inbox keeps
  running, and the owner decides.
- `sync.state` is `ok` and no checkout under `sync.checkouts` has a `cause`; right after the start it can be `unknown` until the first round is done. Send the
  owner any other state with its cause. Clean up nothing in a checkout yourself.
- `docker compose ps` shows `inbox` and `sync` running. `sync` keeps its old container when its image content and
  settings did not change; another image ID alone is no fault. In doubt run the dry run from
  [the deployment notes](../../../apps/photo_inbox/OPERATIONS.md#container-on-the-homelab): on `Running` recreate nothing,
  on `Recreate` tell the owner.
- `curl -fsS "$INBOX/jobs"` answers, and no job newly reads "Unterbrochen durch einen Neustart".

If a check fails, send the owner what failed and the last 50 lines of
`docker compose logs --tail 50 inbox`. Do not roll back on your own; the owner decides.

## 5. Report to the owner

In German, short, in your private chat:

```text
Eingang aktualisiert: <alt, 8 Zeichen> → <neu, 8 Zeichen>, Code aktuell.
Neu im Eingang: #<PR> <Titel>, … (git log --first-parent --oneline <alt>..<neu> -- scripts apps/photo_inbox ':(glob)verification/*.py')
Laufende Übernahmen: keine unterbrochen.
```

When nothing was needed, send only "Eingang ist aktuell (<commit>), kein Update nötig." When you
waited or stopped, say why.
