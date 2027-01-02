"""D05/D06 (#679): shared intake, deployment, durable alias groups and one alias PR."""
from datetime import datetime, timezone
from io import BytesIO
import json
import re
import subprocess
from uuid import uuid4
import zipfile

import runner
from card_pages import read_social, write_social
from yourls_cards import ASSET_BASE_URL, BATCH_LIMIT, SHORT_BASE, card_plan, request, select_keyword, verify_public_page, verify_redirect
from yourls_cards import outage as yourls_outage


RETRY_DELAY, RETRIES = 15 * 60, 2  # owner decision 2026-11-30 (#679): an outage retries itself twice


def outage(error):
    """GitHub, the network or the site did not answer, or answered 404 or 5xx. Red CI, a refused photo or
    a catalogue conflict are decisions and wait for the owner's „Erneut versuchen“."""
    return yourls_outage(error) or isinstance(error, (runner.Unseen, subprocess.TimeoutExpired))


def retry_later(run, batch, token):
    """The automatic retry, only for the failure that scheduled it: any later start, by the owner or the
    night, takes the token, so the batch is then left as that attempt left it. A restart of the inbox
    schedules a pending one again (`resume_waiting`)."""
    with run.queue_lock:
        state = runner.read_state(folder(run, batch))
        if state.get("retryToken") == token and state.get("status") == "failed":
            enqueue(run, batch, automatic=True)


def folder(run, batch):
    if not re.fullmatch(r"[0-9a-f]{32}", batch):
        raise ValueError("Invalid nightly batch id")
    return run.root / runner.WORK / "night-batches" / batch


def pending(run):
    return runner.read_state(run.root / runner.WORK / "publication").get("items", [])


def defer(run, items):
    path = run.root / runner.WORK / "publication"
    before = pending(run)
    after = sorted(set(before).union(items))
    if after != before:
        path.mkdir(parents=True, exist_ok=True)
        runner.write_state(path, {"items": after, "status": "pending"})


def reconciled(run, items, run_id):
    path = run.root / runner.WORK / "publication"
    remaining = sorted(set(pending(run)).difference(items))
    if path.exists():
        runner.write_state(path, {"items": remaining, "status": "pending" if remaining else "done",
                                  "verifiedAt": runner.now(), "verifiedItems": sorted(items), "publishRun": run_id})


def verify_publication(repo, items):
    """Read-only final reconciliation, without the protected YOURLS credential."""
    if not items:
        return
    local = read_social(repo)
    fresh = "?v=" + uuid4().hex[:12]  # past a cached copy: Pages serves with max-age=600
    public = {row["itemId"]: row for row in json.loads(request(ASSET_BASE_URL + "data/social.json" + fresh, 2 * 1024 * 1024))["shares"]}
    for item in items:
        if public.get(item) != local[item]:
            raise runner.RunError(f"Der öffentliche Social-Datenstand für {item} ist noch nicht abgeglichen.")
        plan, preview = card_plan(item, None, repo)
        verify_public_page(plan, preview, repo)
        if local[item].get("shortAlias"):
            verify_redirect(plan)


def excluded(state, batch):
    return state.get("batch") == batch and state.get("batchExcluded")


def members(state):
    return [job for job in state.get("active", state["jobs"]) if job not in state.get("excluded", [])]


def queue_member(run, batch, state, job, resumed=False):
    """Queue one member of a batch again with its frozen approval, unless it is gone or left out. One a
    restart cut off keeps its place in the order."""
    if not re.fullmatch(r"[0-9a-f]{64}", job):
        raise ValueError("Invalid nightly job id")
    current = runner.read_state(run.root / job)
    if not (run.root / job / "job.json").is_file() or excluded(current, batch):
        return
    if "intake" not in current.get("done", []):
        current["approval"] = state["approvals"][job]
    current.update(status="queued", batch=batch, batchExcluded=False, origin="night", error=None,
                   queuedAt=resumed and current.get("queuedAt") or runner.now(), startedAt=None, finishedAt=None)
    runner.write_state(run.root / job, current)
    run.waiting.add(job)


def enqueue(run, batch, automatic=False, resumed=False):
    path = folder(run, batch)
    state = runner.read_state(path)
    jobs = members(state)
    marker = "night:" + batch
    if state.get("status") == "done" or marker in run.waiting or any(job in run.waiting for job in jobs):
        return False
    for job in jobs:  # an unreadable member stops here, before another one is marked as queued
        excluded(runner.read_state(run.root / job), batch)
    for job in jobs:
        queue_member(run, batch, state, job, resumed)
    # a start by the owner or the nightly round grants the automatic retries again
    runner.write_state(path, dict(state, status="queued", retryToken=None,
                                **({} if automatic else {"autoRetries": 0, "resumes": 0})))
    run.waiting.add(marker)
    run.jobs.put(marker)
    return True


def resume_batch(run, batch):
    """Carry on a batch a restart cut off, at most `runner.RESUMES` times in a row."""
    path = folder(run, batch)
    state = runner.read_state(path)
    if "night:" + batch not in run.waiting and state.get("resumes", 0) < runner.RESUMES:
        runner.write_state(path, dict(state, resumes=state.get("resumes", 0) + 1))
        enqueue(run, batch, automatic=True, resumed=True)


def resume_waiting(run):
    """After a restart: a cut-off batch without photos, which no job names, and the pending retries of an
    outage, whose 15 minutes start anew."""
    for path in sorted((run.root / runner.WORK / "night-batches").glob("*/" + runner.STATE)):
        batch = path.parent.name
        try:
            state = runner.read_state(path.parent)
            if state.get("status") in ("queued", "running") and not state["jobs"]:
                resume_batch(run, batch)
            elif state.get("status") == "failed" and state.get("retryToken"):
                run.later(RETRY_DELAY, lambda batch=batch, token=state["retryToken"]: retry_later(run, batch, token))
        except Exception as error:  # noqa: BLE001 - one broken record must not stop the start
            print(f"Neustart: Sammellauf {batch[:12]} nicht fortgesetzt ({type(error).__name__}).", flush=True)


def create(run, jobs):
    batch = uuid4().hex
    path = folder(run, batch)
    path.mkdir(parents=True)
    approvals = {job: frozen_approval(run.root / job) for job in jobs}
    runner.write_state(path, {"jobs": jobs, "approvals": approvals, "status": "queued", "groups": [],
                              "branch": "intake/night-" + batch + "-aliases",
                              "intakeBranch": "intake/night-" + batch})
    return batch


def frozen_approval(path):
    state = runner.read_state(path)
    if state.get("pr") or state.get("pushed") or "intake" in state.get("done", []):
        return state.get("approval")  # None is the pre-#672 path, not a new approval
    return runner.approval(path)


def partition(run, ready):
    batches, fresh = [], []
    for job in dict.fromkeys(ready):
        state = runner.read_state(run.root / job)
        if job in run.waiting:
            continue
        if state.get("batch") and not excluded(state, state["batch"]):
            batches.append(state["batch"])
        else:
            fresh.append(job)
    return batches, fresh


def incomplete_publications(run):
    batches = []
    for path in (run.root / runner.WORK / "night-batches").glob("*/" + runner.STATE):
        state = runner.read_state(path.parent)
        if not state["jobs"] and state.get("status") != "done":
            batches.append(path.parent.name)
    return batches


def schedule(run, ready):
    batches, fresh = partition(run, ready)
    batches.extend(incomplete_publications(run))
    queued = []
    if fresh or not batches and not run.waiting and pending(run):
        batches.append(create(run, fresh))
    for batch in dict.fromkeys(batches):
        if enqueue(run, batch):
            queued.extend(runner.read_state(folder(run, batch))["jobs"])
    path = run.root / runner.WORK / runner.NIGHT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"at": runner.now(), "jobs": queued}) + "\n", encoding="utf-8", newline="\n")


def checked_results(payload, items, rows):
    results = payload if isinstance(payload, list) else [payload]
    if len(results) != len(items) or {row["itemId"] for row in results} != set(items):
        raise ValueError("Alias artifact does not match the frozen group")
    for row in results:
        if row.get("status") != "verified":
            continue
        checked_assignment(row, rows)
    return results


def checked_assignment(row, rows):
    expected = select_keyword(rows, row["itemId"], None)
    if (row.get("shortAlias") != expected or row.get("shortUrl") != SHORT_BASE + expected or
            row.get("targetUrl") != ASSET_BASE_URL + "cards/" + row["itemId"] + "/" or
            row.get("redirectStatus") not in (301, 302, 303, 307, 308)):
        raise ValueError("Alias artifact has a different assignment or no verified redirect")


class Batch:
    def __init__(self, run, batch):
        self.runner, self.batch, self.folder = run, batch, folder(run, batch)
        self.state = runner.read_state(self.folder)
        self.printings = {}

    def printing(self, state):
        """The job's printing on the alias step's checkout, read once per job: each group's results are
        matched against every job, and reading the catalogue each time cost about 30 s a group (#679)."""
        key = (state["specimen"], (state.get("approval") or {}).get("itemId"))
        if key not in self.printings:
            self.printings[key] = self.runner.filed_printing(state)
        return self.printings[key]

    def save(self):
        runner.write_state(self.folder, self.state)

    def states(self):
        return [(job, runner.read_state(self.runner.root / job)) for job in self.state.get("active", [])]

    def run(self):
        self.state.update(status="running", error=None, startedAt=runner.now(), finishedAt=None)
        self.save()
        try:
            if "active" not in self.state:
                self.file()
            self.stage("publish")
            self.publish()
            self.stage("alias")
            self.aliases()
            self.stage("alias-pr")
            self.alias_pr()
            for job, state in self.states():
                runner.write_state(self.runner.root / job, dict(state, status="done", step=None,
                                   done=list(runner.STEPS), error=None, finishedAt=runner.now()))
            self.state.update(status="done", step=None, error=None, finishedAt=runner.now())
            self.save()
        except (*runner.STEP_ERRORS, TypeError, zipfile.BadZipFile) as error:
            self.fail(str(error), retry=outage(error))
        finally:
            with self.runner.queue_lock:
                self.release()

    def release(self):
        for job in self.state["jobs"]:
            state = runner.read_state(self.runner.root / job)
            if not state or state.get("batch") == self.batch and not state.get("batchExcluded"):
                self.runner.waiting.discard(job)
        self.runner.waiting.discard("night:" + self.batch)

    def stage(self, name):
        self.state["step"] = name
        self.save()
        for job, state in self.states():
            runner.write_state(self.runner.root / job, dict(state, step=name, status="running", error=None,
                               startedAt=state.get("startedAt") or runner.now(), finishedAt=None))

    def file(self):
        self.state.setdefault("intakeBranch", "intake/night-" + self.batch)
        self.state["step"] = "intake"
        self.save()
        if self.landed():
            self.finish_intake()
            return
        already, todo = self.filing_jobs()
        self.runner.prepare()
        remote = self.runner.remote_head(self.state["intakeBranch"])
        if remote and remote not in self.state.get("intakePushed", []):
            self.runner.foreign_branch(self.state["intakeBranch"])
        self.state["alreadyMerged"] = already
        self.state["filed"] = self.assemble(todo)
        self.save()
        if self.state["filed"]:
            self.lock_filed()
            self.merge_intake()
        self.finish_intake()

    def landed(self):
        number = self.state.get("pr")
        if number:
            return bool(self.runner.github.pull(number).get("merged_at"))
        if not self.state.get("intakePushed"):
            return False
        pull = self.runner.github.pull_for(self.state["intakeBranch"])
        if not pull or not pull.get("merged_at"):
            return False
        self.state.update(pr=pull["number"], prHead=self.state["intakePushed"][-1])
        self.save()
        return True

    def filing_jobs(self):
        already, todo = [], []
        for job in members(self.state):
            path = self.runner.root / job
            current = runner.read_state(path)
            if current.get("batch") != self.batch or not (path / "job.json").is_file():
                continue
            if self.previous_merge(path, current):
                already.append(job)
            elif job not in self.state.get("excluded", []):
                self.remember_single(job, current)
                todo.append(job)
        return already, todo

    def previous_merge(self, path, current):
        if "merge" in current.get("done", []):
            return True
        prior = self.state.get("replaced", {}).get(path.name)
        number = prior["number"] if prior else current.get("pr")
        if not number or number == self.state.get("pr"):
            return False
        pull = self.runner.github.pull(number)
        if pull.get("merged_at"):
            current.update(pr=number, prHead=pull["head"]["sha"])
            current.setdefault("done", []).append("merge")
            runner.write_state(path, current)
            return True
        if not current.get("approval"):
            self.runner.run(path.name, steps=("intake", "merge"), finish=False)
            resumed = runner.read_state(path)
            if "merge" in resumed.get("done", []):
                return True
            self.exclude(path.name, resumed["error"])
        return False

    def remember_single(self, job, current):
        number, specimen = current.get("pr"), current.get("specimen")
        if not specimen or number and number == self.state.get("pr"):
            return
        branch = f"intake/{specimen}"
        if not number:
            pull = self.runner.github.pull_for(branch)
            if not pull or pull.get("merged_at"):
                return
            number = pull["number"]
        self.state.setdefault("replaced", {})[job] = {
            "number": number, "branch": branch, "pushed": current.get("pushed", []),
        }
        self.save()

    def assemble(self, todo):
        branch = self.state["intakeBranch"]
        self.runner.git(self.runner.data, "switch", "-q", "-C", branch, "origin/main")
        base = self.runner.git(self.runner.data, "rev-parse", "HEAD")
        while True:
            commits = self.file_jobs(todo)
            if not commits:
                return []
            try:
                self.local_gate()
            except runner.RunError:
                bad, reason = self.gate_refusal(base, commits)
                self.exclude(bad, reason)
                todo = [job for job, _sha in commits if job != bad]
            else:
                return [job for job, _sha in commits]

    def file_jobs(self, todo):
        commits = []
        for job in todo:
            path = self.runner.root / job
            current = runner.read_state(path)
            current.update(status="running", step="intake", error=None, startedAt=runner.now())
            runner.write_state(path, current)
            before = self.runner.git(self.runner.data, "rev-parse", "HEAD")
            try:
                self.runner.intake_commit(path, current, batch=True)
            except runner.IntakeRefused as error:
                self.reset_checkout(before)
                self.exclude(job, str(error))
                continue
            runner.write_state(path, current)
            commits.append((job, self.runner.git(self.runner.data, "rev-parse", "HEAD")))
        return commits

    def reset_checkout(self, head):
        self.runner.git(self.runner.data, "reset", "-q", "--hard", head)
        self.runner.git(self.runner.data, "clean", "-q", "-fd")

    def local_gate(self):
        self.runner.check_script("scripts/regen.py", "--photos", str(self.runner.photos), "--base", "origin/main")

    def gate_refusal(self, base, commits):
        """Diagnose only a failed group gate. The first failing prefix adds one rejectable photo."""
        self.reset_checkout(base)
        self.local_gate()  # an environmental/base failure is never blamed on a photo
        low, high = 0, len(commits) - 1
        while low < high:
            mid = (low + high) // 2
            self.reset_checkout(commits[mid][1])
            try:
                self.local_gate()
            except runner.RunError:
                high = mid
            else:
                low = mid + 1
        job, head = commits[low]
        self.reset_checkout(head)
        try:
            self.local_gate()
        except runner.RunError as error:
            reason = str(error)
        else:
            raise runner.RunError("Der Fehler im lokalen Sammel-Gate ließ sich keinem Foto zuordnen.")
        self.reset_checkout(base)
        return job, reason

    def exclude(self, job, message):
        with self.runner.queue_lock:
            path = self.runner.root / job
            current = runner.read_state(path)
            self.state.setdefault("excluded", []).append(job)
            if self.state.get("pr") and current.get("pr") == self.state["pr"]:
                prior = self.state.get("replaced", {}).get(job, {})
                current.update(pr=prior.get("number"), prHead=None, pushed=prior.get("pushed", []))
            runner.write_state(path, dict(current, status="failed", error=message, batchExcluded=True,
                                          finishedAt=runner.now()))
            self.save()
            self.runner.waiting.discard(job)

    def merge_intake(self):
        run, path = self.runner, self.runner.data
        self.state["step"] = "merge"
        run.git(path, "add", "-A")
        tree = run.git(path, "write-tree")
        red = self.state.get("red", {}).get(tree, [])
        if len(red) >= 2:
            raise runner.RunError(f"Zwei rote CI-Versuche für denselben Katalogstand. {red[-1]['message']}")
        dirty = run.git(path, "status", "--porcelain")
        self.state["intakePublic"] = runner.public(run.git(path, "diff", "--cached", "--name-only").splitlines())
        if dirty or red:
            run.git(path, "commit", "-q", "--allow-empty", "-m",
                    f"Build the nightly intake catalogue (#679, attempt {len(red) + 1})")
        self.state["redHead"] = red[-1]["head"] if red else None
        title = "File the nightly batch from the photo inbox (#679)"
        run.publish_branch(self.folder, self.state, "pr", self.state["intakeBranch"], title, title)
        self.save()
        self.mark_filed("merge")
        self.wait_ci(tree)

    def wait_ci(self, tree):
        head = self.state["prHead"]
        try:
            self.runner.land(self.state["pr"], head, self.state["intakePushed"])
        except runner.CheckFailed as error:
            failures = self.state.setdefault("red", {}).setdefault(tree, [])
            if not any(failure["head"] == head for failure in failures):
                failures.append({"head": head, "message": str(error)})
            self.save()
            if len(failures) >= 2:
                raise runner.RunError(f"Zwei rote CI-Versuche für denselben Katalogstand. {error}") from error
            raise

    def lock_filed(self):
        for job in self.state["filed"]:
            path = self.runner.root / job
            current = runner.read_state(path)
            done = current.setdefault("done", [])
            if "intake" not in done:
                done.append("intake")
                runner.write_state(path, current)

    def mark_filed(self, step):
        for job in self.state["filed"]:
            path = self.runner.root / job
            current = runner.read_state(path)
            current.update(pr=self.state["pr"], prHead=self.state["prHead"], step=step, status="running")
            done = current.setdefault("done", [])
            if "intake" not in done:
                done.append("intake")
            if step == "publish" and "merge" not in done:
                done.append("merge")
            runner.write_state(path, current)

    def finish_intake(self):
        filed = self.state["filed"]
        if filed:
            self.runner.land(self.state["pr"], self.state["prHead"], self.state["intakePushed"])
            self.runner.prepare()
            for job in filed:
                self.runner.filed_printing(runner.read_state(self.runner.root / job))
            self.mark_filed("publish")
            self.retire_singles()
        self.state["active"] = self.state["alreadyMerged"] + filed
        self.save()

    def retire_singles(self):
        replaced = self.state.get("replaced", {})
        for job in self.state["filed"]:
            if job in replaced:
                self.runner.retire_intake(replaced[job], self.state["pr"])
                del replaced[job]
                self.save()

    def publish(self):
        if self.state.get("published"):
            self.publish_jobs()
            return
        self.runner.prepare()
        if "publicCheckedItems" not in self.state and self.needs_publication():
            items = set(pending(self.runner))
            items.update(self.runner.filed_printing(state) for _job, state in self.states() if not state.get("keeps"))
            self.state["publicCheckedItems"] = sorted(items)
            self.save()
        if "publicCheckedItems" in self.state:
            self.reconcile_deployment()
        self.state["published"] = True
        self.save()
        self.publish_jobs()

    def needs_publication(self):
        return bool(self.state.get("intakePublic") or pending(self.runner)) or any(
            state.get("publish", True) and "publish" not in state.get("done", []) for _job, state in self.states())

    def reconcile_deployment(self):
        """The public site checked against the deployment, looked at again while Pages still serves an
        older copy: right after the run, a cache can hold the previous one for up to ten minutes."""
        run = self.runner.workflow(self.folder, self.state, "pages.yml", {})
        deadline = datetime.now(timezone.utc) + self.runner.public_wait
        while True:
            try:
                head, deployed = self.deployed(run)
                break
            except (runner.RunError, ValueError, OSError, subprocess.SubprocessError):
                if datetime.now(timezone.utc) >= deadline:
                    raise
            self.runner.sleep(self.runner.poll)
        items, repo = self.state["publicCheckedItems"], self.runner.data
        self.runner.prepare()
        latest = read_social(repo)
        # A later data PR can change an already pending item while this deployment is retried.
        reconciled(self.runner, [item for item in items if deployed.get(item) == latest.get(item)], run["id"])
        self.state.update(publishRun=run["id"], publicHead=head, publicCheckedAt=runner.now())

    def deployed(self, run):
        """The commit the public site serves, at or after the deployment's and on main, and its social
        rows, once the public pages carry them."""
        head, items = self.runner.public_head(), self.state["publicCheckedItems"]
        repo = self.runner.data
        if not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head):
            raise runner.RunError("Die veröffentlichte Website meldet keinen gültigen Commit.")
        self.runner.git(repo, "fetch", "-q", "origin", head)
        self.runner.git(repo, "merge-base", "--is-ancestor", run["head_sha"], head)
        self.runner.git(repo, "fetch", "-q", "origin", "main")
        self.runner.git(repo, "merge-base", "--is-ancestor", head, "FETCH_HEAD")
        self.runner.git(repo, "checkout", "-q", "--detach", head)
        deployed = read_social(repo)
        self.runner.verify_publication(items)
        return head, deployed

    def publish_jobs(self):
        for job, state in self.states():
            if "publish" not in state.setdefault("done", []):
                state["done"].append("publish")
            state["publishRun"] = self.state.get("publishRun") or state.get("publishRun")
            runner.write_state(self.runner.root / job, state)

    def alias_inputs(self):
        rows, todo = read_social(self.runner.data), []
        for job, state in self.states():
            if state.get("keeps"):
                continue
            item = self.printing(state)
            recorded = rows[item].get("shortAlias")
            if recorded and not state.get("alias"):
                state.update(alias=recorded, aliasItem=item, aliasReused=True)
                if "alias" not in state.setdefault("done", []):
                    state["done"].append("alias")
                runner.write_state(self.runner.root / job, state)
            if not state.get("alias"):
                todo.append(item)
        return rows, todo

    def add_groups(self, todo):
        outstanding = {item for index, group in enumerate(self.state["groups"])
                       if not runner.read_state(self.folder / f"alias-{index}").get("handled") for item in group}
        todo = list(dict.fromkeys(item for item in todo if item not in outstanding))
        self.state["groups"].extend(todo[index:index + BATCH_LIMIT] for index in range(0, len(todo), BATCH_LIMIT))
        self.save()

    def aliases(self):
        self.runner.prepare()
        self.printings = {}  # main may have moved since an earlier attempt
        self.replay()
        rows, todo = self.alias_inputs()
        self.add_groups(todo)
        for index, items in enumerate(self.state["groups"]):
            if not runner.read_state(self.folder / f"alias-{index}").get("handled"):
                self.group(index, items, rows)
        missing = {self.printing(state) for _job, state in self.states() if not state.get("alias") and not state.get("keeps")}
        if missing:
            # every missing short link failed because YOURLS or the site did not answer: an outage (#679)
            error = runner.Unseen if all(self.last_outcome(item).get("outage") for item in missing) else runner.RunError
            raise error("Ein Kurzlink fehlt noch. Bestätigte Teilerfolge bleiben gespeichert; erneut versuchen.")

    def last_outcome(self, item):
        found = {}
        for index in range(len(self.state["groups"])):
            for row in runner.read_state(self.folder / f"alias-{index}").get("outcomes", []):
                found = row if row["itemId"] == item else found
        return found

    def replay(self):
        rows = read_social(self.runner.data)
        for index, items in enumerate(self.state["groups"]):
            state = runner.read_state(self.folder / f"alias-{index}")
            if state.get("handled"):
                for row in checked_results(state["outcomes"], items, rows):
                    self.apply(row, state["runId"])

    def group(self, index, items, rows):
        path = self.folder / f"alias-{index}"
        path.mkdir(exist_ok=True)
        state = runner.read_state(path)
        if not state.get("handled"):
            run = self.runner.workflow(path, state, "yourls-pilot.yml", {"item_ids": " ".join(items)}, allow_failure=True)
            artifact = self.runner.artifact(run["id"], "yourls-verified")
            try:
                if artifact is None:
                    raise ValueError("No alias artifact")
                with zipfile.ZipFile(BytesIO(artifact)) as archive:
                    results = checked_results(json.loads(archive.read("yourls-result.json")), items, rows)
            except (ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
                results = [{"itemId": item, "status": "failed", "error": str(error)} for item in items]
            state.update(handled=True, outcomes=results, runId=run["id"])
            runner.write_state(path, state)
        for row in state["outcomes"]:
            self.apply(row, state["runId"])

    def apply(self, row, run_id):
        for job, state in self.states():
            if state.get("keeps") or row["itemId"] != self.printing(state):
                continue
            state["aliasRun"] = run_id
            if row.get("status") == "verified":
                state.update(alias=row["shortAlias"], aliasItem=row["itemId"])
                if "alias" not in state.setdefault("done", []):
                    state["done"].append("alias")
            elif not state.get("alias"):
                state["error"] = row.get("error") or "Kurzlink nicht bestätigt."
            runner.write_state(self.runner.root / job, state)

    def alias_pr(self):
        self.runner.prepare()
        rows = read_social(self.runner.data)
        items, changed = [], False
        for _job, state in self.states():
            if state.get("keeps"):
                continue
            item = self.runner.filed_printing(state)
            if state.get("aliasItem") != item or state["alias"] != select_keyword(rows, item, None):
                raise runner.RunError("Der bestätigte Kurzlink gehört nicht mehr zur eingefrorenen Zuordnung.")
            items.append(item)
            changed |= rows[item].get("shortAlias") != state["alias"]
            rows[item]["shortAlias"] = state["alias"]
        if changed:
            write_social(self.runner.data, rows.values())
            self.runner.git(self.runner.data, "switch", "-q", "-C", self.state["branch"])
            self.runner.check_script("scripts/regen.py", "--base", "origin/main")
            message = "Record the nightly batch's verified short links (#679)"
            self.runner.git(self.runner.data, "add", "-A")
            self.runner.git(self.runner.data, "commit", "-q", "-m", message)
            self.runner.publish_branch(self.folder, self.state, "aliasPr", self.state["branch"], message, message)
            self.save()
            self.runner.land(self.state["aliasPr"], self.state.get("aliasPrHead"), self.state.get("pushed", []))
        if changed or self.state.get("aliasPr"):
            defer(self.runner, items)
        for job, state in self.states():
            state["aliasPr"] = self.state.get("aliasPr")
            runner.write_state(self.runner.root / job, state)

    def fail(self, message, retry=False):
        count = self.state.get("autoRetries", 0)
        if retry and count < RETRIES:
            token = self.state["retryToken"] = uuid4().hex
            self.state["autoRetries"] = count + 1
            message += f" Neuer Versuch automatisch in 15 Minuten ({count + 1} von {RETRIES})."
            self.runner.later(RETRY_DELAY, lambda: retry_later(self.runner, self.batch, token))
        self.state.update(status="failed", error=message, finishedAt=runner.now(), resumes=0)
        self.save()
        for job in members(self.state):
            path = self.runner.root / job
            state = runner.read_state(path)
            if state.get("batch") != self.batch or excluded(state, self.batch) or not path.is_dir():
                continue
            if self.state.get("publishRun"):
                state["publishRun"] = self.state["publishRun"]
            runner.write_state(path, dict(state, status="failed", step=self.state.get("step"), error=message,
                                          finishedAt=runner.now()))
