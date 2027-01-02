"""Intake without an agent on the Homelab (#659, owner decisions of 2026-11-24 in #654).

A job with its printing, approved corners and a passed number check is filed by `intake.py` in the
runner's own clones, and then, without an agent: its pull request is merged on green CI, `Publish site`
runs, `Provision Snoredex short links` verifies the card's alias, and the alias is recorded in a second
pull request merged on green CI. The Posts tab builds the draft once `sync` has pulled main.

Every finished step is written beside the job (`intake-run.json`), so a run that stops anywhere starts
again where it stopped, by itself after a restart of the inbox: the archive copy is found again by its bytes (`intake.py`), an existing pull
request is reused, a merged one is not merged twice, a recorded alias is not recorded twice.

A branch on GitHub is never overwritten unless it holds a commit this run pushed (#674), and a pull
request is merged only at the head the run pushed, once every check main's rules require passed there.

A workflow is dispatched once and followed by the id of the run GitHub started (#673), never by its
time: a foreign run of the same workflow decides nothing here. The dispatch is written beside the job
before GitHub hears of it, with a request token the run carries in its title, so an answer lost on the
way is found again by that title. A new dispatch follows only a run that clearly failed, or a dispatch
that clearly started none.

An approval holds for exactly one printing (#672, owner decision D01): queuing freezes the photo, its
printing and its corners beside the run. Intake starts only on unchanged inputs, and before anything
leaves for the printing (the short link, the alias PR) the run checks that main filed its SPEC for the
frozen printing. A run from before the freeze takes the printing main filed its SPEC for.

The same worker returns published orders' permalinks through a data PR (#646). It freezes each batch
beside the run, validates and builds locally, and merges only on the required checks at its pushed
head. New targets join the next batch; an unchanged completed batch costs no Git/API work or write.
This imports only posts the owner's click already sent; it starts no post and no Pages run.

Access lives only in the Homelab's environment (#654): `INTAKE_GITHUB_TOKEN`, a token for pull
requests, merges and workflow runs in snoredex-data, and `PHOTOS_DEPLOY_KEY`, the path of a deploy key
for snoredex-photos only.
"""

from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener
from uuid import uuid4
import zipfile

from overview import Catalogue
from permalinks import add_links
from posting import NoRedirect, published_links

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
# ponytail: the allowlist of the runner's own checkout, not the clone's; both are main once the inbox is updated
import publish  # noqa: E402
from card_pages import write_social  # noqa: E402

REPO = "m4s-ai/snoredex-data"
DATA_URL = f"https://github.com/{REPO}.git"
PHOTOS_URL = "ssh://github.com/m4s-ai/snoredex-photos.git"  # as user git, set in GIT_SSH_COMMAND
# git asks for the token through this script, which reads it from the environment: never a file or argv
# GitHub's published SSH host keys (api.github.com/meta, "ssh_keys"); renew the file when GitHub rotates one
KNOWN_HOSTS = Path(__file__).resolve().parent / "github_known_hosts"
ASKPASS = '#!/bin/sh\ncase "$1" in Username*) echo x-access-token ;; *) echo "$INTAKE_GITHUB_TOKEN" ;; esac\n'
STATE = "intake-run.json"
RESULT = "intake-result.json"  # what intake.py filed (`intake.outcome`), in the runner's work folder
WORK = ".work"  # the runner's own clones in the private data folder; the page lists hash folders only
NIGHT = "nightly.json"  # when the last nightly round ran and which jobs it queued (#685), in WORK
STEPS = ("intake", "merge", "publish", "alias", "alias-pr")
FAILED = {"failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale"}
PASSED = {"success", "neutral", "skipped"}  # what GitHub accepts for a required check
# GitHub lists a run as it accepts its dispatch: a request token no listed run carries after this started none
GRACE = timedelta(minutes=10)
RESUMES = 3  # restarts in a row that carry a run on by themselves: one that brings the inbox down must end
IDENTITY = {"GIT_AUTHOR_NAME": "SnoreDex inbox", "GIT_COMMITTER_NAME": "SnoreDex inbox",
            "GIT_AUTHOR_EMAIL": "snoredex-inbox@users.noreply.github.com",
            "GIT_COMMITTER_EMAIL": "snoredex-inbox@users.noreply.github.com"}


class RunError(Exception):
    """A step that cannot finish; the message is shown at the job, in the inbox's language."""


class Unseen(RunError):
    """GitHub answered 404 or 5xx, or not at all. For a run or a pull request GitHub itself just named, that
    is a moment of lag, not an answer: on the night of 2026-11-30 a look at a running short-link run said
    404 and stopped all 96 jobs."""


class IntakeRefused(RunError):
    """One photo cannot be filed; other members of its batch can continue."""


class CheckFailed(RunError):
    """GitHub reported a completed red check at the expected head."""


STEP_ERRORS = (RunError, OSError, subprocess.SubprocessError, KeyError, ValueError)  # a step that stops its run


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_state(folder):
    path = Path(folder) / STATE
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_state(folder, state):
    path = Path(folder) / STATE
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(dict(state, updatedAt=now()), indent=1) + "\n", encoding="utf-8", newline="\n")
    for attempt in range(50):  # Windows refuses the replace while the page reads the file; Linux never
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == 49:
                raise
            time.sleep(0.05)


def read_night(root):
    """The last nightly round (#685): {"at", "jobs"}, or None before the first one."""
    path = Path(root) / WORK / NIGHT
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def approval(folder):
    """What "Übernehmen" approves: the photo, its printing, its corners and the owner's choice for a printing
    that already shows an owner photo, as the job holds them now."""
    path = Path(folder) / "job.json"
    job = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return {"photoSha256": job.get("sha256") or Path(folder).name, "itemId": job.get("itemId"),
            "corners": job.get("corners"), "cornersApprovedAt": job.get("cornersApprovedAt"),
            "ownerPhoto": job.get("ownerPhoto"), "approvedAt": now()}


def public(paths):
    """Whether a change reaches the Pages artifact: a file publish.py names, or one of a tree it copies."""
    return any(path in publish.FILES or any(path.startswith(tree + "/") and Path(path).suffix.lower() in kinds
                                            for tree, kinds in publish.TREES) for path in paths)


def filed(state, result, changed):
    """Take in what intake.py filed (#675). A SPEC whose printing keeps its owner photo is a further piece
    of evidence (D03): the run ends after the merge, with a deploy only when the filing changed what Pages
    serves, and without a short link or a share row."""
    state.update(specimen=result["specimen"], keeps=result["keeps"], replaces=result.get("replaces"),
                 publish=public(changed))


def assignment_lock(state):
    """Why the printing and the corners may not change now, or None (D01): from "Übernehmen" until the
    run ends, and for good once the run filed its SPEC for the approved printing."""
    if "intake" in state.get("done", []):
        return (f"Gesperrt: {state.get('specimen')} ist für diesen Druck angelegt. Ist die Zuordnung falsch, "
                "muss diese SPEC im Katalog korrigiert werden.")
    if state.get("status") in ("queued", "running"):
        return ("Gesperrt, solange die Übernahme läuft. Hält sie vor dem Anlegen an, lassen sich Druck und "
                "Ecken wieder ändern.")
    return None


def required_result(runs, required):
    """pending while a required check has no completed run, failure when one did not pass, else success."""
    for name, app in required:
        run = next((run for run in runs if run["name"] == name and app in (None, run["app"]["id"])), None)
        if run is None or run["status"] != "completed":
            return "pending"
        if run["conclusion"] not in PASSED:
            return "failure"
    return "success"


class GitHub:
    """The few REST calls the run needs, with the token from the environment."""

    def __init__(self, token, repo=REPO, api="https://api.github.com"):
        self.token, self.base, self.opener = token, f"{api}/repos/{repo}", build_opener(NoRedirect)  # an artifact's storage URL gets no token
        self.repo, self.owner = repo, repo.split("/")[0]

    def call(self, method, path, body=None):
        request = Request(self.base + path, method=method, data=json.dumps(body).encode() if body else None,
                          headers={"Accept": "application/vnd.github+json", "Authorization": "token " + self.token,
                                   "X-GitHub-Api-Version": "2022-11-28"})
        try:
            with self.opener.open(request, timeout=60) as response:
                raw = response.read()
        except HTTPError as error:
            if error.code in (301, 302, 303, 307):
                return {"location": error.headers["Location"]}
            unseen = error.code == 404 or error.code >= 500
            raise (Unseen if unseen else RunError)(
                f"GitHub {method} {path}: {error.code} {error.read()[:200].decode(errors='replace')}")
        except (URLError, TimeoutError) as error:
            raise Unseen(f"GitHub {method} {path}: keine Antwort ({error})") from error
        return json.loads(raw) if raw else {}

    def pull_for(self, branch):
        pulls = self.call("GET", f"/pulls?state=all&head={self.owner}:{branch}")
        return pulls[0] if pulls else None

    def open_pull(self, branch, title, body):
        return self.call("POST", "/pulls", {"title": title, "head": branch, "base": "main", "body": body})

    def pull(self, number):
        return self.call("GET", f"/pulls/{number}")

    def required_checks(self):
        """The (name, app id) of every check main's rules require before a merge (#674)."""
        return [(check["context"], check.get("integration_id")) for rule in self.call("GET", "/rules/branches/main")
                if rule["type"] == "required_status_checks" for check in rule["parameters"]["required_status_checks"]]

    def check_runs(self, sha):
        """The commit's check runs, and whether GitHub listed them all. A stranger's fork can open a PR at
        the same public commit; the runs that PR caused say nothing about this repository's own."""
        found = self.call("GET", f"/commits/{sha}/check-runs?per_page=100")
        started = self.call("GET", f"/actions/runs?head_sha={sha}&per_page=100")["workflow_runs"]
        foreign = {run["check_suite_id"] for run in started
                   if (run.get("head_repository") or {}).get("full_name") != self.repo}
        return ([run for run in found["check_runs"] if run["check_suite"]["id"] not in foreign],
                found["total_count"] <= len(found["check_runs"]))

    def checks(self, sha, required):
        """failure when any check run on the commit failed or a required one did not pass; success only
        when every required check passed there and no other check is still running; else pending. Other
        green checks never stand in for a required one (#674), and a running side check is waited for: a
        merge must not outrun a check that then fails (night of 2026-11-29, #890). GitHub lists each
        name's latest run, a skipped one passes as it does for GitHub."""
        runs, complete = self.check_runs(sha)
        if any(run["conclusion"] in FAILED for run in runs):
            return "failure"
        if not complete or any(run["status"] != "completed" for run in runs):
            return "pending"  # a cut list cannot show that every required check passed
        return required_result(runs, required)

    def failed_checks(self, sha, required):
        runs, _complete = self.check_runs(sha)
        required_names = {name for name, _app in required}
        return ", ".join(sorted({run["name"] for run in runs if run["status"] == "completed" and (
            run["conclusion"] in FAILED or run["name"] in required_names and run["conclusion"] not in PASSED
        )})) or "unbekannter Check"

    def reopen_pull(self, number):
        return self.call("PATCH", f"/pulls/{number}", {"state": "open"})

    def supersede(self, pull, replacement):
        if pull["state"] == "open":
            body = (pull.get("body") or "") + f"\n\nAbgelöst durch den Sammel-Intake-PR #{replacement} (#679)."
            self.call("PATCH", f"/pulls/{pull['number']}", {"state": "closed", "body": body})

    def merge(self, number, sha):
        self.call("PUT", f"/pulls/{number}/merge", {"sha": sha, "merge_method": "merge"})

    def dispatch(self, workflow, inputs):
        """Start a workflow on main; the id of the run GitHub started, or None when its answer names none."""
        answer = self.call("POST", f"/actions/workflows/{workflow}/dispatches",
                           {"ref": "main", "inputs": inputs, "return_run_details": True})
        return answer.get("workflow_run_id")

    def run(self, run_id):
        return self.call("GET", f"/actions/runs/{run_id}")

    def runs_titled(self, workflow, request, dispatched_at):
        """The ids of the dispatched runs on main whose title carries `request`, or None when GitHub did not
        list them all. The list reaches a day before the dispatch, so a clock off by hours still finds it."""
        since = (datetime.fromisoformat(dispatched_at) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        found = self.call("GET", f"/actions/workflows/{workflow}/runs?event=workflow_dispatch&branch=main"
                                 f"&per_page=100&created={quote('>=' + since)}")
        if found["total_count"] > len(found["workflow_runs"]):
            return None
        return [run["id"] for run in found["workflow_runs"] if request in (run.get("display_title") or "")]

    def artifact(self, run_id, name):
        """The bytes of a run's artifact, or None when the run left none."""
        found = self.call("GET", f"/actions/runs/{run_id}/artifacts")["artifacts"]
        artifact = next((item for item in found if item["name"] == name), None)
        if artifact is None:
            return None
        location = self.call("GET", f"/actions/artifacts/{artifact['id']}/zip")["location"]
        with build_opener().open(location, timeout=120) as response:
            return response.read()


# git's words for a remote it could not reach: an outage, retried like GitHub's 5xx (#679)
UNREACHABLE = re.compile(r"could not resolve host|connection (timed out|reset|refused)|early eof|remote end hung up|"
                         r"operation timed out|ssh: connect to host|returned error: 5\d\d", re.IGNORECASE)


def later(seconds, action):
    """Run `action` once after `seconds`, on a thread that never holds the inbox open."""
    timer = threading.Timer(seconds, action)
    timer.daemon = True
    timer.start()


class Runner:
    """One run at a time, in order; the page and the nightly round only queue job ids."""

    def __init__(self, root, github, key=None, urls=(DATA_URL, PHOTOS_URL), sleep=time.sleep, poll=30,
                 patience=timedelta(minutes=45), grace=GRACE, public_wait=timedelta(minutes=15), photos_reference=None):
        self.root, self.github, self.sleep, self.poll, self.patience = Path(root), github, sleep, poll, patience
        self.grace, self.public_wait, self.later = grace, public_wait, later
        self.urls = urls
        # the inbox's own photo-archive checkout: a fresh photos clone borrows its objects instead of
        # holding a second copy of every original (2026-12-10)
        self.references = (None, photos_reference)
        self.data, self.photos = self.root / WORK / "snoredex-data", self.root / WORK / "snoredex-photos"
        self.env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS=str(self.root / WORK / "askpass.sh"),
                        **IDENTITY)
        if key:
            self.env["GIT_SSH_COMMAND"] = (f"ssh -i {key} -o User=git -o IdentitiesOnly=yes "
                                           "-o StrictHostKeyChecking=yes "
                                           f"-o UserKnownHostsFile={KNOWN_HOSTS.as_posix()}")
        self.jobs, self.waiting = queue.Queue(), set()
        self.queue_lock = threading.RLock()

    # --- the queue ------------------------------------------------------------------------------
    def submit(self, job_id, origin="button"):
        """Queue a job once; a queued or running job is not queued again. The button and the night both
        land here, so both freeze the approval; a run that filed already keeps the one it filed for. The
        run records who queued it, "button" or "night" (#685)."""
        with self.queue_lock:
            state = read_state(self.root / job_id)
            if state.get("batch") and not state.get("batchExcluded"):
                from night_batch import enqueue
                return enqueue(self, state["batch"])
            if job_id in self.waiting:
                return False
            self.waiting.add(job_id)
            if "intake" not in state.get("done", []):
                state["approval"] = approval(self.root / job_id)
            write_state(self.root / job_id, dict(state, status="queued", error=None, origin=origin,
                                                 queuedAt=now(), startedAt=None, finishedAt=None, resumes=0))
            self.jobs.put(job_id)
            return True

    def recover(self):
        """Mark the runs a restart cut off and return their jobs, in the order they were queued; `resume`
        carries them on, and one it leaves waits for the button or the night."""
        cut = []
        for path in self.root.glob(f"*/{STATE}"):
            try:
                state = read_state(path.parent)
                interrupted = state.get("status") in ("queued", "running")
            except (OSError, ValueError, AttributeError) as error:  # one damaged record must not stop the start
                print(f"Neustart: Lauf von {path.parent.name[:12]} nicht lesbar ({type(error).__name__}).", flush=True)
                continue
            if interrupted:
                write_state(path.parent, dict(state, status="failed", error="Unterbrochen durch einen Neustart.",
                                              finishedAt=now()))
                cut.append((state.get("queuedAt") or "", state["status"] != "running", path.parent.name))
        return [job_id for *_, job_id in sorted(cut)]

    def resume(self, cut):
        """Queue the runs a restart cut off again, each with the approval it was queued with. What a run
        finished stays done, so it carries on at the step it was at. A batch is queued once, as a whole."""
        from night_batch import resume_batch, resume_waiting
        for job_id in cut:
            try:
                state = read_state(self.root / job_id)
                if state.get("batch") and not state.get("batchExcluded"):
                    resume_batch(self, state["batch"])
                elif state.get("resumes", 0) < RESUMES and (self.root / job_id / "job.json").is_file():
                    write_state(self.root / job_id, dict(state, status="queued", error=None, startedAt=None,
                                                         finishedAt=None, resumes=state.get("resumes", 0) + 1))
                    self.waiting.add(job_id)
                    self.jobs.put(job_id)
            except Exception as error:  # noqa: BLE001 - one broken record must not stop the start
                print(f"Neustart: {job_id[:12]} nicht fortgesetzt ({type(error).__name__}).", flush=True)
        resume_waiting(self)

    def unlock(self):
        """Drop the lock files a killed git left in the runner's own clones, which nothing else uses: each
        would stop every later run."""
        for clone in (self.data, self.photos):
            for lock in (clone / ".git").rglob("*.lock"):
                lock.unlink(missing_ok=True)

    def start(self):
        self.unlock()
        self.resume(self.recover())

        def loop():
            while True:
                self.process_next()

        threading.Thread(target=loop, name="intake-runner", daemon=True).start()

    def process_next(self, timeout=60):
        """One queue turn; permalink PRs share this worker so they never race intake's clones."""
        try:
            job_id = self.jobs.get(timeout=timeout)
        except queue.Empty:
            job_id = None
        try:
            if job_id is not None:
                if job_id.startswith("night:"):
                    from night_batch import Batch
                    Batch(self, job_id.removeprefix("night:")).run()
                else:
                    self.run(job_id)
            self.record_posts()
        except Exception as error:  # noqa: BLE001 - one broken job or link record must not stop the queue
            print(f"Übernahme {str(job_id or 'Post-Permalinks')[:64]}: {error}", flush=True)
        finally:
            self.waiting.discard(job_id)

    def nightly(self, ready, hour=3):
        """Each night at `hour` (UTC), queue every job `ready()` names, failed ones included."""
        def loop():
            while True:
                current = datetime.now(timezone.utc)
                due = current.replace(hour=hour, minute=0, second=0, microsecond=0)
                time.sleep(((due if due > current else due + timedelta(days=1)) - current).total_seconds())
                self.try_night_round(ready)

        threading.Thread(target=loop, name="intake-nightly", daemon=True).start()

    def try_night_round(self, ready):
        """Keep the nightly scheduler alive across an unexpected round failure."""
        try:
            self.night_round(ready)
        except Exception as error:  # noqa: BLE001 - the next scheduled round must still run
            print(f"Nachtlauf abgebrochen ({type(error).__name__}). Nächster Termin bleibt aktiv.", flush=True)

    def night_round(self, ready):
        """D05/D06 (#679): queue durable shared batches; button jobs still run immediately."""
        from night_batch import schedule
        with self.queue_lock:
            schedule(self, ready())

    # --- one run --------------------------------------------------------------------------------
    def run(self, job_id, steps=STEPS, finish=True):
        folder = self.root / job_id
        if not (folder / "job.json").is_file():
            return  # moved to the trash after it was queued: nothing to file
        state = read_state(folder)
        state.setdefault("done", [])
        state.update(startedAt=now(), finishedAt=None)
        try:
            self.refile(folder, state)
            for name in steps:
                if name not in state["done"]:
                    state.update(step=name, error=None)
                    write_state(folder, dict(state, status="running"))
                    getattr(self, "step_" + name.replace("-", "_"))(folder, state)
                    state["done"].append(name)
                    write_state(folder, dict(state, status="running"))
            if finish:
                write_state(folder, dict(state, status="done", step=None, error=None, finishedAt=now()))
        except STEP_ERRORS as error:
            write_state(folder, dict(state, status="failed", error=str(error) or type(error).__name__,
                                     finishedAt=now()))

    def refile(self, folder, state):
        """A filing whose pull request never merged is filed again on the current main: its old head can
        stay red or conflict for good once main moves on. "intake" stays done throughout, since it marks
        the SPEC as filed (the assignment lock, the frozen approval): a failed re-filing keeps both. The
        approval is the frozen one, intake.py finds the pushed photo again by its bytes (same SPEC), and
        push() replaces only this run's own commit. A run from before #672 froze no approval to file
        against: it resumes at the merge as it did."""
        done = state["done"]
        if "intake" in done and "merge" not in done and state.get("approval"):
            if not state.get("pr") or not self.github.pull(state["pr"]).get("merged_at"):
                state.update(step="intake", error=None)
                write_state(folder, dict(state, status="running"))
                self.step_intake(folder, state)

    def git(self, cwd, *args):
        done = subprocess.run(["git", "-C", str(cwd), *args], env=self.env, capture_output=True, text=True,
                              timeout=600)
        if done.returncode:
            output = (done.stderr or done.stdout).strip()
            raise (Unseen if UNREACHABLE.search(output) else RunError)(f"git {args[0]}: {output[-300:]}")
        return done.stdout.strip()

    def record_posts(self):
        """Return published links through one durable data PR, in the intake worker's own clones.
        Completed, unchanged orders cost no Git/API call or write. A pending batch stays frozen until
        main carries it; targets published meanwhile join the next batch."""
        folder = self.root / WORK / "permalinks"
        state = read_state(folder)
        links = published_links(self.root)
        if not state or state.get("status") == "done":
            if not links or state.get("links") == links:
                return
            state = {"links": links, "branch": "posts/permalinks-" + uuid4().hex[:12]}
        folder.mkdir(parents=True, exist_ok=True)
        write_state(folder, dict(state, status="running", error=None))
        try:
            self.import_posts(folder, state)
            write_state(folder, dict(state, status="done", error=None, finishedAt=now()))
        except STEP_ERRORS as error:
            write_state(folder, dict(state, status="failed", error=str(error), finishedAt=now()))
            print(f"Post-Permalinks: {error}", flush=True)

    def import_posts(self, folder, state):
        self.prepare()
        added = add_links(self.data, state["links"])
        if not added:
            if state.get("pr"):
                self.defer_publication(state["links"])
            return  # already on main, including a merge whose answer went missing
        self.git(self.data, "switch", "-q", "-C", state["branch"])
        self.check_script("scripts/regen.py", "--base", "origin/main")
        message = f"Record {added} published platform permalinks from the photo inbox (#646)"
        self.git(self.data, "add", "-A")
        self.git(self.data, "commit", "-q", "-m", message)
        self.publish_branch(folder, state, "pr", state["branch"], message, message)
        write_state(folder, dict(state, status="running"))
        self.land(state["pr"], state.get("prHead"), state.get("pushed", []))
        self.defer_publication(state["links"])

    def defer_publication(self, items):
        from night_batch import defer
        defer(self, items)

    def verify_publication(self, items):
        from night_batch import verify_publication
        verify_publication(self.data, items)

    def public_head(self):
        from night_batch import ASSET_BASE_URL, request
        fresh = "?v=" + uuid4().hex[:12]  # past a cached copy: Pages serves with max-age=600
        return json.loads(request(ASSET_BASE_URL + "collector_deployment.json" + fresh, 65536))["artifactCommit"]

    def check_script(self, script, *args):
        done = subprocess.run([sys.executable, script, *args], cwd=self.data, env=self.env,
                              capture_output=True, text=True, timeout=1800)
        if done.returncode:
            output = (done.stdout + done.stderr).strip()
            print(f"{script}: {output}", file=sys.stderr, flush=True)  # the state keeps one line
            raise RunError(f"{script} schlägt fehl: " + (output.splitlines() or ["?"])[-1])

    def prepare(self):
        """Both clones at origin/main with nothing of an earlier run left; they are the runner's own."""
        askpass = Path(self.env["GIT_ASKPASS"])
        askpass.parent.mkdir(parents=True, exist_ok=True)
        askpass.write_text(ASKPASS, encoding="utf-8", newline="\n")
        askpass.chmod(0o700)
        for url, path, reference in zip(self.urls, (self.data, self.photos), self.references):
            if not (path / ".git").is_dir():
                path.parent.mkdir(parents=True, exist_ok=True)
                borrow = ["--reference-if-able", str(reference)] if reference else []
                self.git(path.parent, "clone", "-q", *borrow, url, path.name)
            self.git(path, "fetch", "-q", "--prune", "origin")  # origin/<branch> is what the remote holds now
            self.git(path, "checkout", "-q", "-f", "-B", "main", "origin/main")
            self.git(path, "clean", "-q", "-fd")
            # a branch an earlier attempt left would stop intake.py's own `switch -c intake/SPEC-nnnn`
            for branch in self.git(path, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split():
                if branch != "main":
                    self.git(path, "branch", "-q", "-D", branch)

    def step_intake(self, folder, state):
        self.prepare()
        self.intake_commit(folder, state)
        branch = f"intake/{state['specimen']}"
        self.publish_branch(folder, state, "pr", branch, f"File {state['specimen']} from the photo inbox (#656)",
                            self.git(self.data, "log", "-1", "--format=%B"))

    def intake_commit(self, folder, state, batch=False):
        self.check_approval(folder, state)
        result = self.root / WORK / RESULT
        result.unlink(missing_ok=True)  # an earlier attempt's answer is not this one's
        args = ["--batch"] if batch else []
        if state.get("specimen") and state.get("approval"):
            args.extend(("--expected-specimen", state["specimen"]))
        done = subprocess.run([sys.executable, str(self.data / "apps/photo_inbox/intake.py"), str(folder),
                               "--photos", str(self.photos), "--result", str(result), *args], cwd=self.data,
                              env=self.env, capture_output=True, text=True, timeout=1800)
        if done.returncode:
            output = (done.stderr or done.stdout).strip()
            print(f"intake.py {folder.name}: {output}", file=sys.stderr, flush=True)  # the state keeps one line
            lines = output.splitlines()
            # exit 3 or an unreachable remote: the photo archive, not the photo, failed; the nightly batch
            # retries an outage instead of dropping the photo (2026-12-10)
            outage = done.returncode == 3 or UNREACHABLE.search(output)
            error = Unseen if outage else IntakeRefused if done.returncode == 2 else RunError
            raise error(lines[-1] if lines else f"intake.py endete mit {done.returncode}")
        filed(state, json.loads(result.read_text(encoding="utf-8")),
              self.git(self.data, "diff", "--name-only", "HEAD~1", "HEAD").splitlines())

    @staticmethod
    def check_approval(folder, state):
        job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
        frozen = state.get("approval") or {}
        if frozen.get("photoSha256") and frozen["photoSha256"] != (job.get("sha256") or folder.name):
            raise IntakeRefused("Das Foto stimmt nicht mit der eingefrorenen Freigabe überein.")
        if not frozen.get("itemId") or [job.get(key) for key in ("itemId", "corners", "ownerPhoto")] != [
                frozen["itemId"], frozen.get("corners"), frozen.get("ownerPhoto")]:
            raise IntakeRefused("Druck, Ecken oder die Wahl zum vorhandenen Foto weichen von der Freigabe bei "
                                "„Übernehmen“ ab. "
                                "Bitte prüfen, dann „Erneut versuchen“.")

    def publish_branch(self, folder, state, key, branch, title, message):
        """Bring the runner's branch to GitHub and reuse or open its pull request, as state[key] with the
        head it must merge at as state[key + "Head"]. A merged pull request gets no new action (#674)."""
        pull = self.github.pull_for(branch)
        if pull and pull.get("merged_at"):
            state[key] = pull["number"]
            return
        state[key + "Head"] = self.push(folder, state, branch)
        if pull and pull["state"] == "closed" and branch == state.get("intakeBranch"):
            pull = self.github.reopen_pull(pull["number"])
        elif pull is None or pull["state"] == "closed":
            pull = self.github.open_pull(branch, title, f"{message}\n\nOpened by the photo inbox's intake run (#659).")
        state[key] = pull["number"]

    def push(self, folder, state, branch):
        """The head the remote branch holds once it carries this filing (#674). The same files on it are
        reused as they are; a commit this run pushed earlier is replaced, by a lease on exactly that commit;
        anything else is someone else's: it stays, and the run stops."""
        remote = self.remote_head(branch)
        tree = self.git(self.data, "rev-parse", "HEAD^{tree}")
        batch = branch == state.get("intakeBranch")
        pushed = state.setdefault("intakePushed" if batch else "pushed", [])
        if "jobs" in state and remote and remote not in pushed:
            self.foreign_branch(branch)
        if remote and remote != state.get("redHead") and self.git(self.data, "rev-parse", f"{remote}^{{tree}}") == tree:
            return remote
        if remote and remote not in pushed:
            self.foreign_branch(branch)
        head = self.git(self.data, "rev-parse", "HEAD")
        self.check_script("verification/publication_audit.py")
        pushed.append(head)  # beside the job before GitHub has it: a push whose answer is lost is still ours
        write_state(folder, dict(state, status="running"))
        self.git(self.data, "push", "-q", f"--force-with-lease=refs/heads/{branch}:{remote}", "origin",
                 f"HEAD:refs/heads/{branch}")
        return head

    def remote_head(self, branch):
        return self.git(self.data, "for-each-ref", "--format=%(objectname)", f"refs/remotes/origin/{branch}")

    @staticmethod
    def foreign_branch(branch):
        raise RunError(f"Auf GitHub trägt {branch} einen fremden Stand. Er bleibt unverändert; bitte prüfen, "
                       "dann „Erneut versuchen“.")

    def retire_intake(self, replaced, replacement):
        """Close the superseded PR. Delete only the unchanged branch proven to be runner-authored."""
        pull = self.github.pull(replaced["number"])
        if pull.get("merged_at") or replaced["number"] == replacement:
            return
        branch, sha = replaced["branch"], pull["head"]["sha"]
        if pull["head"]["ref"] != branch or pull["base"]["ref"] != "main":
            raise RunError(f"PR #{pull['number']} gehört nicht zum ersetzten Intake-Branch.")
        self.github.supersede(pull, replacement)
        ref = f"refs/heads/{branch}"
        remote = self.git(self.data, "ls-remote", "--heads", "origin", ref).split()
        if remote and remote[0] == sha and sha in replaced["pushed"]:
            self.delete_owned_intake(branch, sha)

    def delete_owned_intake(self, branch, sha):
        if not branch.startswith("intake/SPEC-") or not branch.removeprefix("intake/SPEC-").isdigit():
            return
        ref = f"refs/heads/{branch}"
        self.git(self.data, "fetch", "-q", "origin", sha)
        authors = self.git(self.data, "log", "--format=%ae %ce", f"origin/main..{sha}").splitlines()
        identity = f"{IDENTITY['GIT_AUTHOR_EMAIL']} {IDENTITY['GIT_COMMITTER_EMAIL']}"
        # no commit beyond main: the batch filed the same commit (same content, same second), and the
        # branch holds nothing main lacks; a foreign author anywhere keeps it
        if set(authors) <= {identity}:
            self.git(self.data, "push", "-q", f"--force-with-lease={ref}:{sha}", "origin", ":" + ref)

    def step_merge(self, _folder, state):
        self.land(state["pr"], state.get("prHead"), state.get("pushed", []))

    def land(self, number, head, ours=()):
        """Merge a pull request at the head the run pushed, once every check main requires passed there
        (#674). A red check, or a head someone else moved, stops the run with its link; so does a main
        that requires no check, since then nothing proves the gate ran. A pull request merged by hand
        whose head only merged main in cleanly counts as landed (#1674). A run from before #674 recorded
        no head and merges at the one it finds. GitHub's 404 or 5xx while CI runs is waited out; if it
        lasts the whole patience, the outage is what stops the run (#679)."""
        deadline = datetime.now(timezone.utc) + self.patience
        pull = unseen = None
        while datetime.now(timezone.utc) < deadline:
            try:
                pull, unseen = self.github.pull(number), None
                if self.land_once(number, head, ours, pull):
                    return
            except Unseen as error:
                unseen = error  # a merge GitHub took despite a 5xx shows as merged on the next look
            self.sleep(self.poll)
        if unseen:
            raise unseen
        raise RunError(f"PR #{number} wurde nicht rechtzeitig grün: " + (pull["html_url"] if pull else f"#{number}"))

    def foreign_head(self, head, sha, ours, pull):
        """A head the run did not push: on an open pull request, one that is none of its own pushes; on a
        merged one, any head but its last push and clean merges of main on top of it (#1674)."""
        if not head or sha == head:
            return False
        if pull.get("merged_at"):
            return not self.main_merges_only(head, sha, pull)
        return sha not in ours

    def main_merges_only(self, head, sha, pull):
        """True when the merged head is the run's own head with nothing on top but clean merges of main:
        each commit from `sha` back to `head` along first parents merges a commit of main's own line
        before this pull request landed, and its tree is the one Git's own merge of its parents writes
        (`git merge-tree`, which refuses a conflict). That is how a stale branch is brought up to date by
        hand; anything else stays foreign."""
        merge = pull.get("merge_commit_sha")
        if not merge:
            return False
        self.git(self.data, "fetch", "-q", "origin", "main")
        line = set(self.git(self.data, "rev-list", "--first-parent", merge + "^1").split())
        commit = sha
        while commit != head:
            parents = self.git(self.data, "rev-list", "--parents", "-n1", commit).split()[1:]
            if len(parents) != 2 or parents[1] not in line or not self.plain_merge(commit, *parents):
                return False
            commit = parents[0]
        return True

    def plain_merge(self, commit, first, second):
        try:
            merged = self.git(self.data, "merge-tree", "--write-tree", first, second).split()[0]
        except RunError:  # a conflict: whatever the commit holds was resolved by hand
            return False
        return merged == self.git(self.data, "rev-parse", commit + "^{tree}")

    def land_once(self, number, head, ours, pull):
        """True once the pull request is merged; False while its checks still run."""
        sha = pull["head"]["sha"]
        if self.foreign_head(head, sha, ours, pull):
            raise RunError(f"PR #{number} trägt einen anderen Stand als den der Übernahme und wird nicht "
                           f"gemergt: {pull['html_url']}")
        if pull.get("merged_at"):
            return True
        required = self.github.required_checks()
        if head and sha != head:  # this run's earlier commit: GitHub has not taken in the new push yet
            return False
        if not required:
            raise RunError(f"main verlangt keine Pflichtchecks; ohne sie wird PR #{number} nicht gemergt.")
        return self.merge_when_green(number, sha, required, pull["html_url"])

    def merge_when_green(self, number, sha, required, url):
        """Merge once every required check passed; False while they run, CheckFailed once one is red."""
        result = self.github.checks(sha, required)
        if result == "failure":
            checks = self.github.failed_checks(sha, required)
            raise CheckFailed(f"Die CI von PR #{number} ist rot ({checks}): {url}")
        if result == "success":
            self.github.merge(number, sha)
            return True
        return False

    def workflow(self, folder, state, name, inputs, allow_failure=False):
        """Start a workflow on main once and wait for exactly the run it started (#673). By default,
        anything but success stops the run; a batch may read a failed run's per-item artifact (#679).
        A run that clearly failed is forgotten, so the next start dispatches anew;
        one still running, or not found yet, is waited for again by the next start."""
        record = self.dispatched(folder, state, name, inputs)
        deadline = datetime.now(timezone.utc) + self.patience
        while True:
            try:
                run, unseen = self.own_run(folder, state, name, record), None
            except Unseen as error:
                run, unseen = None, error  # looked at again until the patience runs out; the run's id stays
            if run and run["status"] == "completed":
                if run["conclusion"] != "success" and not allow_failure:
                    del state["runs"][name]
                    raise RunError(f"{name} endete mit {run['conclusion']}: {run['html_url']}")
                return run
            if datetime.now(timezone.utc) >= deadline:
                if unseen:
                    raise unseen  # GitHub did not answer to the end: an outage, which a nightly batch retries
                raise RunError(f"{name} wurde nicht rechtzeitig fertig: {run['html_url']}" if run else
                               f"{name}: Ob GitHub den Lauf gestartet hat, ist ungeklärt. „Erneut versuchen“ "
                               "sucht ihn wieder; neu gestartet wird erst, wenn sicher keiner läuft.")
            self.sleep(self.poll)

    def artifact(self, run_id, name):
        """A finished run's artifact; GitHub's 404 or 5xx is waited out like a look at the run."""
        deadline = datetime.now(timezone.utc) + self.patience
        while True:
            try:
                return self.github.artifact(run_id, name)
            except Unseen:
                if datetime.now(timezone.utc) >= deadline:
                    raise
            self.sleep(self.poll)

    def dispatched(self, folder, state, name, inputs):
        """This job's dispatch of the workflow: the earlier one, or a new one written down before GitHub
        hears of it, with the request token the run carries in its title."""
        runs = state.setdefault("runs", {})
        record = runs.get(name)
        if record and not record["runId"] and self.never_started(name, record):
            record = None
        if record is None:
            record = runs[name] = {"request": "inbox-" + uuid4().hex[:16], "dispatchedAt": now(), "runId": None}
            write_state(folder, dict(state, status="running"))
            run_id = self.github.dispatch(name, dict(inputs, request=record["request"]))
            self.save_workflow_run(folder, state, name, record, run_id)
        return record

    @staticmethod
    def save_workflow_run(folder, state, name, record, run_id):
        record["runId"] = run_id
        # The link survives a failed run leaving the dispatch record. The step records success separately.
        if name == "pages.yml" and run_id:
            state["publishRun"] = run_id
        write_state(folder, dict(state, status="running"))

    def never_started(self, name, record):
        """Certain that a dispatch whose answer went missing started no run: the grace is over and GitHub
        lists every run since, none of them with the request token."""
        waited = datetime.now(timezone.utc) - datetime.fromisoformat(record["dispatchedAt"])
        return waited >= self.grace and self.github.runs_titled(name, record["request"], record["dispatchedAt"]) == []

    def own_run(self, folder, state, name, record):
        """The run the dispatch started; while GitHub's answer is missing, the one run titled with the
        request token, else None."""
        if not record["runId"]:
            found = self.github.runs_titled(name, record["request"], record["dispatchedAt"])
            if not found or len(found) > 1:
                return None
            self.save_workflow_run(folder, state, name, record, found[0])
        elif name == "pages.yml" and state.get("publishRun") != record["runId"]:
            self.save_workflow_run(folder, state, name, record, record["runId"])
        return self.github.run(record["runId"])

    def step_publish(self, folder, state):
        if state.get("publish", True):  # a filing that changed nothing Pages serves needs no deploy (#675)
            self.workflow(folder, state, "pages.yml", {})

    def printing(self, state):
        """The printing this run delivers to, checked on main before anything leaves for it: main must
        file the run's SPEC for the frozen printing. A run from before the freeze takes main's."""
        self.prepare()
        return self.filed_printing(state)

    def filed_printing(self, state):
        """The same frozen-identity guard on an already prepared checkout (shared nightly batch)."""
        filed = Catalogue(self.data).filed_item(state["specimen"])
        if filed is None:
            raise RunError(f"Auf main ist {state['specimen']} keinem Druck eindeutig zugeordnet. "
                           "Bitte den Katalog prüfen, dann „Erneut versuchen“.")
        frozen = (state.get("approval") or {}).get("itemId") or filed
        if filed != frozen:
            raise RunError(f"Auf main gehört {state['specimen']} zu einem anderen Druck als bei „Übernehmen“ "
                           "freigegeben. Der Lauf hält an, bevor etwas für den Druck rausgeht; bitte den Katalog "
                           "prüfen.")
        return frozen

    def step_alias(self, folder, state):
        if state.get("keeps"):
            return  # a further piece of evidence has no social order: no short link, no share row (D03)
        item_id = self.printing(state)
        run = self.workflow(folder, state, "yourls-pilot.yml", {"item_ids": item_id})
        found = self.artifact(run["id"], "yourls-verified")
        del state["runs"]["yourls-pilot.yml"]  # the run has answered; another verification is another run
        if found is None:
            raise RunError("Der Lauf hat kein Ergebnis yourls-verified hinterlassen.")
        with zipfile.ZipFile(BytesIO(found)) as archive:
            result = json.loads(archive.read("yourls-result.json"))
        if result.get("status") != "verified" or result.get("itemId") != item_id:
            raise RunError(f"Der Kurzlink wurde nicht bestätigt: {result.get('status')}")
        state["alias"], state["aliasItem"] = result["shortAlias"], item_id

    def step_alias_pr(self, folder, state):
        if state.get("keeps"):
            return
        item_id = self.printing(state)
        if state.get("aliasItem") != item_id:  # verified for another printing, or before #672 said for which
            self.step_alias(folder, state)
        path = self.data / "data/social.json"
        rows = json.loads(path.read_text(encoding="utf-8"))["shares"]
        row = next((row for row in rows if row["itemId"] == item_id), None)
        if row is None:
            raise RunError("Der Druck hat auf main keine Share-Zeile.")
        if row.get("shortAlias") == state["alias"]:
            if state.get("aliasPr"):
                self.defer_publication([item_id])
            return  # recorded already, by this run before it stopped or by hand
        row["shortAlias"] = state["alias"]
        write_social(self.data, rows)
        branch = f"intake/{state['specimen']}-alias"
        self.git(self.data, "switch", "-q", "-C", branch)
        self.check_script("scripts/regen.py", "--base", "origin/main")
        message = (f"Record the verified short link of {state['specimen']}\n\n{item_id} -> {state['alias']}, "
                   "verified by Provision Snoredex short links (#659).")
        self.git(self.data, "add", "-A")
        self.git(self.data, "commit", "-q", "-m", message)
        self.publish_branch(folder, state, "aliasPr", branch, f"Record the short link of {state['specimen']}", message)
        write_state(folder, dict(state, status="running"))
        self.land(state["aliasPr"], state.get("aliasPrHead"), state.get("pushed", []))
        self.defer_publication([item_id])
