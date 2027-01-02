"""A10: shared nightly deployment and durable alias groups, with local Git and a simulated GitHub."""
from io import BytesIO
from datetime import timedelta
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import zipfile

import night_batch
import runner
from test_runner import BUILD_STUB, Crash, StandIn, alias, commit_on, filings, git, raising, remote, social_on

FAKE_INTAKE = '''import json, os, pathlib, subprocess, sys
data, photos, job = pathlib.Path.cwd(), pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[1])
source = json.loads((job / "job.json").read_text())
n = source["number"]
spec = f"SPEC-{n:04d}"
count = pathlib.Path(os.environ["FAKE_COUNT"])
count.write_text(str(int(count.read_text()) + 1) if count.exists() else "1")
if source.get("refuse"):
    print("Synthetic refused intake", file=sys.stderr)
    sys.exit(2)
photo = photos / (spec + ".jpg")
if not photo.exists():
    photo.write_bytes(b"photo" + str(n).encode())
    for args in (["add", "-A"], ["commit", "-q", "-m", spec], ["push", "-q"]):
        subprocess.run(["git", "-C", str(photos), *args], check=True)
if "--expected-specimen" in sys.argv:
    assert sys.argv[sys.argv.index("--expected-specimen") + 1] == spec and photo.is_file()
if "--batch" not in sys.argv:
    subprocess.run(["git", "switch", "-q", "-c", "intake/" + spec, "origin/main"], check=True)
path = data / "data/specimens.json"
records = json.loads(path.read_text())
records["specimens"].append({"specimenId": spec, "photographedBy": "collection owner", "citedBy": ["printing-" + str(n)]})
path.write_text(json.dumps(records))
path = data / "data/social.json"
social = json.loads(path.read_text())
row = {"itemId": source["itemId"], "specimenId": spec, "instagramPosts": []}
if source.get("alias"):
    row["shortAlias"] = source["alias"]
social["shares"].append(row)
path.write_text(json.dumps(social) + "\\n")
(data / "index.html").write_text(spec + "\\n")
subprocess.run(["git", "add", "-A"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "File " + spec], check=True)
pathlib.Path(sys.argv[sys.argv.index("--result") + 1]).write_text(json.dumps(
    {"branch": "intake/" + spec, "specimen": spec, "itemId": source["itemId"], "keeps": None}))
'''


class GitHub(StandIn):
    def __init__(self, data):
        super().__init__(data)
        self.bad, self.published, self.artifact_reads = set(), [], []
        self.unreachable = set()  # items whose provisioning met a YOURLS or site outage (#679)

    def dispatch(self, workflow, inputs):
        if workflow == "pages.yml":
            self.published = social_on(self.remote, "main")
        run_id = super().dispatch(workflow, inputs)
        if workflow == "yourls-pilot.yml" and (self.bad | self.unreachable).intersection(inputs["item_ids"].split()):
            self.runs[-1]["conclusion"] = "failure"
        return run_id

    def start_run(self, workflow, inputs, *args):
        run = super().start_run(workflow, inputs, *args)
        run["head_sha"] = git("--git-dir", self.remote, "rev-parse", "main")
        return run

    def artifact(self, run_id, name):
        assert name == "yourls-verified"
        self.artifact_reads.append(run_id)
        run = next(run for run in self.runs if run["id"] == run_id)
        rows = [{"itemId": item, "shortAlias": alias(item), "status": "failed" if item in self.bad | self.unreachable else "verified",
                 "shortUrl": "https://go.m4s.eu/" + alias(item), "redirectStatus": 302,
                 "targetUrl": "https://www.snoredex.app/cards/" + item + "/",
                 **({"outage": True} if item in self.unreachable else {})}
                for item in run["inputs"]["item_ids"].split()]
        if self.wrong_artifact:
            rows[0]["itemId"] = "item-ffffffff-ffff-5fff-8fff-ffffffffffff"
        out = BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("yourls-result.json", json.dumps(rows[0] if len(rows) == 1 else rows))
        return out.getvalue()


FAKE_GATE = '''import json, os, pathlib, sys
if "--photos" in sys.argv:
    counter = pathlib.Path(os.environ["FAKE_COUNT"]).with_name("gate-count")
    counter.write_text(str(int(counter.read_text()) + 1) if counter.exists() else "1")
    records = json.loads(pathlib.Path("data/specimens.json").read_text())["specimens"]
    if any(record["specimenId"] == os.environ.get("FAKE_BAD_SPEC") for record in records):
        sys.exit("Synthetic specimen gate failure")
'''


def setup(temp, count=10, existing=()):
    items = [f"item-{n:08x}-1111-5111-8111-{n:012x}" for n in range(1, count + 1)]
    catalogue = {"meta": {"assetBaseUrl": "https://example.invalid/", "dataAsOf": "2026-11-26"},
                 "localizations": [{"localizationId": "en", "displayName": "English"}], "assets": [],
                 "items": [{"itemId": item, "active": True, "localizationId": "en", "cardName": "Snorlax",
                            "sourcePrintingId": f"printing-{n}", "sourceClaimRefs": []}
                           for n, item in enumerate(items, 1)]}
    data = remote(temp, "data", {"apps/photo_inbox/intake.py": FAKE_INTAKE, "scripts/regen.py": FAKE_GATE,
                                 "verification/publication_audit.py": "", "data/social.json": '{"shares": []}\n',
                                 "scripts/build.py": BUILD_STUB, "data/catalogue.json": json.dumps(catalogue),
                                 "data/specimens.json": json.dumps({"specimens": []}),
                                 "data/images.json": json.dumps({"galleryImages": []})})
    photos = remote(temp, "photos", {"README.md": "archive\n"})
    root = Path(temp) / "inbox"
    jobs = []
    for n, item in enumerate(items, 1):
        job = f"{n:064x}"
        (root / job).mkdir(parents=True)
        (root / job / "job.json").write_text(json.dumps({"id": job, "number": n, "file": "photo.jpg",
            "itemId": item, **({"alias": alias(item)} if n in existing else {})}), encoding="utf-8", newline="\n")
        jobs.append(job)
    os.environ["FAKE_COUNT"] = str(Path(temp) / "intake-count")
    return root, data, photos, jobs, items


def refuse(root, job, refused=True):
    """The stand-in intake.py refuses this job's photo, or files it again."""
    path = root / job / "job.json"
    record = json.loads(path.read_text())
    record.pop("refuse", None)
    if refused:
        record["refuse"] = True
    path.write_text(json.dumps(record), encoding="utf-8", newline="\n")


def make(root, github, data, photos):
    run = runner.Runner(root, github, urls=(data, photos), poll=0, sleep=lambda _: None, public_wait=timedelta(0))
    run.timers = []  # automatic retries, started by the test instead of after 15 minutes
    run.later = lambda seconds, action: run.timers.append((seconds, action))

    def verify(items):
        remote = {row["itemId"]: row for row in github.published}
        local = {row["itemId"]: row for row in json.loads((run.data / "data/social.json").read_text())["shares"]}
        if not all(remote.get(item) == local.get(item) for item in items):
            raise runner.RunError("Public rows do not reconcile against main")

    run.verify_publication = verify
    run.public_head = lambda: next(entry["head_sha"] for entry in reversed(github.runs)
                                   if entry["workflow"] == "pages.yml")
    return run


def dispatched(github, name):
    return [inputs for workflow, inputs in github.dispatched if workflow == name]


def ten_photos():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp)
        github = GitHub(data)
        run = make(root, github, data, photos)
        loads, filed = [], run.filed_printing
        run.filed_printing = lambda state: loads.append(state["specimen"]) or filed(state)
        run.night_round(lambda: jobs)
        assert run.jobs.qsize() == 1, "one durable nightly batch, not ten full individual runs"
        run.process_next(timeout=0)
        assert len(loads) <= 5 * len(jobs), ("each step reads a job's printing once, not once per alias row", len(loads))
        states = [runner.read_state(root / job) for job in jobs]
        assert all(state["status"] == "done" for state in states), states
        assert len(dispatched(github, "pages.yml")) == 1
        groups = dispatched(github, "yourls-pilot.yml")
        assert [len(group["item_ids"].split()) for group in groups] == [10], "ten photos, one short-link run (#679)"
        assert [item for group in groups for item in group["item_ids"].split()] == items
        assert len({state["aliasPr"] for state in states}) == 1 and github.opened == 2
        assert len({state["pr"] for state in states}) == 1
        assert len([number for number in github.merged if number == states[0]["pr"]]) == 1
        history = git("--git-dir", data, "log", "--format=%s", "main").splitlines()
        assert [subject for subject in history if subject.startswith("File SPEC-")] == [
            f"File SPEC-{number:04d}" for number in range(10, 0, -1)]
        assert (Path(temp) / "gate-count").read_text() == "1"
        assert len({state["publishRun"] for state in states}) == 1 and all(state["aliasRun"] for state in states)
        assert filings() == 10
        assert all(row["shortAlias"] == alias(row["itemId"]) for row in social_on(data, "main"))
        # D06: the data PR is not followed by an immediate second deploy. The next round flushes it.
        run.night_round(lambda: [])
        run.process_next(timeout=0)
        assert len(dispatched(github, "pages.yml")) == 2 and len(dispatched(github, "yourls-pilot.yml")) == 1
        assert github.opened == 2
        run.night_round(lambda: [])
        assert run.jobs.empty(), "nothing pending: no further deploy"


def partial_and_restart():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp, count=3)
        github = GitHub(data)
        github.bad = {items[1]}
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        states = [runner.read_state(root / job) for job in jobs]
        assert states[0]["alias"] == alias(items[0]) and states[2]["alias"] == alias(items[2]), states
        assert all(state["status"] == "failed" for state in states)
        assert all(state["step"] == "alias" for state in states), "the report names the actual failed phase"
        assert github.opened == 1 and len(dispatched(github, "yourls-pilot.yml")) == 1
        github.bad.clear()
        run = make(root, github, data, photos)
        run.recover()
        assert run.submit(jobs[1]) and not run.submit(jobs[0]), "a retry queues the owning batch exactly once"
        run.process_next(timeout=0)
        assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
        assert dispatched(github, "yourls-pilot.yml")[-1]["item_ids"] == items[1], "only the failed item is retried"
        assert len(dispatched(github, "pages.yml")) == 1 and github.opened == 2
        assert filings() == 3


def reused_and_button():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp, count=3, existing=(1, 3))
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert dispatched(github, "yourls-pilot.yml") == [{"item_ids": items[1]}]
        assert runner.read_state(root / jobs[0])["aliasReused"]
        assert runner.read_state(root / jobs[2])["aliasReused"]
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        assert run.submit(jobs[0])
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["status"] == "done", runner.read_state(root / jobs[0])
        assert len(dispatched(github, "pages.yml")) == len(dispatched(github, "yourls-pilot.yml")) == 1


def interrupted_dispatch_and_results():
    for phase in ("dispatch", "results"):
        with TemporaryDirectory() as temp:
            root, data, photos, jobs, _items = setup(temp, count=2)
            github = GitHub(data)
            run = make(root, github, data, photos)
            run.night_round(lambda: jobs)
            if phase == "dispatch":
                github.lose_answer = 1
            write, crashed = runner.write_state, []

            def stopped(folder, state):
                write(folder, state)
                if phase == "results" and folder == root / jobs[0] and state.get("alias") and not crashed:
                    crashed.append(True)
                    raise Crash

            with patch("runner.write_state", side_effect=stopped):
                try:
                    run.process_next(timeout=0)
                except Crash:
                    pass
                else:
                    raise AssertionError("the inbox died at the persistence boundary")
            run = make(root, github, data, photos)
            run.recover()
            run.submit(jobs[0])
            run.process_next(timeout=0)
            assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
            assert len(dispatched(github, "pages.yml")) == len(dispatched(github, "yourls-pilot.yml")) == 1
            assert github.opened == 2 and filings() == 2


def restarted(root, github, data, photos):
    """The inbox as a restart brings it up, its worker not running yet."""
    run = make(root, github, data, photos)
    with patch.object(runner.threading, "Thread"):
        run.start()
    return run


def resumes_after_restart():
    """A restart carries a cut-off batch on once, as a whole, and keeps an outage's pending retry."""
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        github.lose_answer = 1
        try:
            run.process_next(timeout=0)
            raise AssertionError("the stand-in cuts the batch off")
        except Crash:
            pass
        run = restarted(root, github, data, photos)
        assert run.jobs.qsize() == 1, "two photos, one batch"
        assert all(runner.read_state(root / job)["status"] == "queued" for job in jobs)
        run.process_next(timeout=0)
        assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
        assert len(dispatched(github, "pages.yml")) == len(dispatched(github, "yourls-pilot.yml")) == 1
        assert github.opened == 2 and filings() == 2
        assert restarted(root, github, data, photos).jobs.empty(), "a finished batch stays finished"
    for count in (1, 0):  # with a photo, and a batch that only publishes, which no job names
        with TemporaryDirectory() as temp:
            root, data, photos, jobs, _items = setup(temp, count=count)
            run = make(root, GitHub(data), data, photos)
            if not count:
                night_batch.defer(run, ["item"])
            run.night_round(lambda jobs=jobs: jobs)
            for _ in range(runner.RESUMES):
                assert restarted(root, GitHub(data), data, photos).jobs.qsize() == 1, count
            assert restarted(root, GitHub(data), data, photos).jobs.empty(), "the restarts in a row are limited"
            run = make(root, GitHub(data), data, photos)
            run.night_round(lambda jobs=jobs: jobs)
            assert run.jobs.qsize() == 1, "the nightly round takes it up again"
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.public_head = raising(TimeoutError("timed out"))
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        run = restarted(root, github, data, photos)
        assert run.jobs.empty() and [seconds for seconds, _action in run.timers] == [900], run.timers
        run.timers.pop()[1]()
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["status"] == "done"
        assert not restarted(root, github, data, photos).timers, "a used retry is not scheduled again"
    with TemporaryDirectory() as temp:  # an attempt that came to its end starts the count of restarts anew
        root, data, photos, jobs, _items = setup(temp, count=1)
        run = make(root, GitHub(data), data, photos)
        run.night_round(lambda: jobs)
        for _ in range(runner.RESUMES):
            run = restarted(root, GitHub(data), data, photos)
        run.public_head = raising(TimeoutError("timed out"))
        run.process_next(timeout=0)
        run.timers.pop()[1]()
        assert restarted(root, GitHub(data), data, photos).jobs.qsize() == 1
    with TemporaryDirectory() as temp:  # the order survives a second restart
        root, data, photos, jobs, _items = setup(temp, count=2)
        run = make(root, GitHub(data), data, photos)
        with patch.object(runner, "now", return_value="2027-01-01T03:00:00+00:00"):
            run.night_round(lambda: jobs[:1])
        run.submit(jobs[1])
        for _ in range(2):
            order = list(restarted(root, GitHub(data), data, photos).jobs.queue)
            assert order[0].startswith("night:") and order[1] == jobs[1], order
    with TemporaryDirectory() as temp:  # a damaged member leaves its neighbour startable, not "queued" for ever
        root, data, photos, jobs, _items = setup(temp, count=2)
        make(root, GitHub(data), data, photos).night_round(lambda: jobs)
        (root / jobs[1] / runner.STATE).write_text("{", encoding="utf-8")
        run = restarted(root, GitHub(data), data, photos)
        assert run.jobs.empty() and not run.waiting, run.waiting
        assert runner.read_state(root / jobs[0])["status"] == "failed"


def wrong_artifact_and_foreign_branch():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        github.wrong_artifact = True
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert all("shortAlias" not in row for row in social_on(data, "main")), "foreign artifact writes no assignment"
        assert all(runner.read_state(root / job)["status"] == "failed" for job in jobs)
        github.wrong_artifact = False
        run.submit(jobs[0])
        run.process_next(timeout=0)
        assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        open_pull = github.open_pull

        def reject_alias(branch, title, body):
            if branch.endswith("-aliases"):
                raise runner.RunError("Synthetic lost PR-open response")
            return open_pull(branch, title, body)

        github.open_pull = reject_alias
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        batch = runner.read_state(root / jobs[0])["batch"]
        branch = runner.read_state(night_batch.folder(run, batch))["branch"]
        foreign = commit_on(data, temp, branch)
        github.open_pull = open_pull
        run.submit(jobs[0])
        run.process_next(timeout=0)
        state = runner.read_state(root / jobs[0])
        assert state["status"] == "failed" and "fremden Stand" in state["error"], state
        assert git("--git-dir", data, "rev-parse", branch) == foreign


def refused_and_public_check():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp, count=3)
        refuse(root, jobs[0])
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["batchExcluded"]
        assert runner.read_state(root / jobs[1])["status"] == "done", "a refused intake does not stop its neighbour"
        assert github.opened == 2 and len(github.merged) == 2
        assert [row["itemId"] for row in social_on(data, "main")] == items[1:]
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        verify = run.verify_publication
        run.verify_publication = raising(runner.RunError("Public check unavailable"))
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["status"] == "failed"
        run.verify_publication = verify
        run.submit(jobs[0])
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["status"] == "done"
        assert len(dispatched(github, "pages.yml")) == 1, "a public-check retry follows the completed deployment"


def stale_public_copy():
    """Right after the deployment Pages can still serve the previous collector_deployment.json; the batch
    looks again instead of failing (#679)."""
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.public_wait = timedelta(minutes=5)
        fresh, served = run.public_head, iter(["not-a-commit", "0" * 40])  # unreadable, then unknown
        run.public_head = lambda: next(served, None) or fresh()
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
        assert len(dispatched(github, "pages.yml")) == 1, "one deployment, looked at until it is served"


def automatic_retry():
    """Owner decision 2026-11-30 (#679): a batch stopped by an outage starts again by itself, twice, 15
    minutes apart; a decision such as a refused public check waits for the owner, whose start grants the
    retries again."""
    from yourls_cards import UnexpectedStatus
    assert night_batch.outage(UnexpectedStatus(502, "u")) and night_batch.outage(UnexpectedStatus(404, "u"))
    assert not night_batch.outage(UnexpectedStatus(403, "u")) and not night_batch.outage(runner.CheckFailed("red"))
    assert night_batch.outage(runner.Unseen("GitHub: 502")) and night_batch.outage(TimeoutError())
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        fresh = run.public_head
        run.public_head = raising(UnexpectedStatus(503, "collector_deployment.json"))
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        for attempt in (1, 2):
            state = runner.read_state(root / jobs[0])
            assert state["status"] == "failed" and f"({attempt} von 2)" in state["error"], state
            assert [seconds for seconds, _action in run.timers] == [900], run.timers
            run.timers.pop()[1]()  # fifteen minutes later
            assert runner.read_state(root / jobs[0])["status"] == "queued"
            run.process_next(timeout=0)
        state = runner.read_state(root / jobs[0])
        assert state["status"] == "failed" and "automatisch" not in state["error"] and not run.timers, state
        run.public_head = fresh
        assert run.submit(jobs[0])  # the owner's start
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["status"] == "done"
        assert len(dispatched(github, "pages.yml")) == 1, "the retries follow the one deployment"
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.verify_publication = raising(runner.RunError("Backlink fehlt"))
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        state = runner.read_state(root / jobs[0])
        assert state["status"] == "failed" and not run.timers and "automatisch" not in state["error"], state
    with TemporaryDirectory() as temp:  # the owner restarts before the timer, and that attempt meets a decision
        root, data, photos, jobs, _items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.public_head = raising(TimeoutError("timed out"))
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert len(run.timers) == 1
        run.verify_publication = raising(runner.RunError("Backlink fehlt"))
        run.public_head = lambda: github.runs[0]["head_sha"]
        assert run.submit(jobs[0])
        run.process_next(timeout=0)
        assert "Backlink fehlt" in runner.read_state(root / jobs[0])["error"]
        run.timers.pop(0)[1]()  # the outage's timer fires after the owner's attempt
        assert runner.read_state(root / jobs[0])["status"] == "failed" and run.jobs.empty(), "a stale timer starts nothing"
    with TemporaryDirectory() as temp:  # YOURLS answered 503 inside the short-link run: its result says outage
        root, data, photos, jobs, items = setup(temp, count=2)
        github = GitHub(data)
        github.unreachable = {items[1]}
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert [seconds for seconds, _action in run.timers] == [900], "a short link lost to an outage retries"
        github.unreachable, github.bad = set(), {items[1]}
        run.timers.pop()[1]()
        run.process_next(timeout=0)
        assert not run.timers and runner.read_state(root / jobs[1])["status"] == "failed", "a refused one does not"


def public_reconciliation():
    with TemporaryDirectory() as temp:
        repo = Path(temp)
        (repo / "data").mkdir()
        item = "item-11111111-1111-5111-8111-111111111111"
        row = {"itemId": item, "specimenId": "SPEC-0001", "shortAlias": "sdtest", "instagramPosts": [],
               "threadsPosts": ["https://www.threads.com/@snoredex/post/abc"]}
        (repo / "data/social.json").write_text(json.dumps({"shares": [row]}), encoding="utf-8", newline="\n")
        with (patch("night_batch.request", return_value=json.dumps({"shares": [row]}).encode()),
              patch("night_batch.card_plan", return_value=({"itemId": item}, "preview.png")) as plan,
              patch("night_batch.verify_public_page") as page, patch("night_batch.verify_redirect") as redirect):
            night_batch.verify_publication(repo, [item])
            plan.assert_called_once_with(item, None, repo)
            page.assert_called_once_with({"itemId": item}, "preview.png", repo)
            redirect.assert_called_once()
        with patch("night_batch.request", return_value=json.dumps({"shares": [dict(row, threadsPosts=[])]}).encode()):
            try:
                night_batch.verify_publication(repo, [item])
            except runner.RunError:
                pass
            else:
                raise AssertionError("a missing published backlink must not pass reconciliation")


def empty_publication_retry(superseded=False):
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp, count=1)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        run.verify_publication = raising(runner.RunError("Read failed"))
        run.night_round(lambda: [])
        run.process_next(timeout=0)
        assert len(dispatched(github, "pages.yml")) == 2
        order = root / ".posts/SPEC-0001/order.json"
        order.parent.mkdir(parents=True)
        order.write_text(json.dumps({"itemId": items[0], "targets": {
            "ig:snoredex": {"status": "published", "permalink": "https://www.instagram.com/p/later/"}
        }}), encoding="utf-8", newline="\n")
        run.record_posts()
        assert social_on(data, "main")[0]["instagramPosts"], "the same pending item changed after deployment"
        if superseded:
            github.dispatch("pages.yml", {"request": "inbox-button"})
        run = make(root, github, data, photos)
        run.night_round(lambda: [])
        run.process_next(timeout=0)
        assert len(dispatched(github, "pages.yml")) == 2 + superseded
        run.night_round(lambda: [])
        if superseded:
            assert run.jobs.empty(), "the newer verified button deploy already carries the permalink"
            return
        assert run.jobs.qsize() == 1, "the newer permalink remains pending"
        run.process_next(timeout=0)
        assert len(dispatched(github, "pages.yml")) == 3
        assert github.published[0]["instagramPosts"] == ["https://www.instagram.com/p/later/"]
        run.night_round(lambda: [])
        assert run.jobs.empty()


def excluded_job_keeps_new_batch():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, items = setup(temp, count=2)
        refuse(root, jobs[0])
        github = GitHub(data)
        github.bad.add(items[1])
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[0])["batchExcluded"]
        refuse(root, jobs[0], refused=False)
        run.night_round(lambda: [jobs[0]])
        run.process_next(timeout=0)
        before = runner.read_state(root / jobs[0])
        assert before["status"] == "done"
        github.bad.clear()
        assert run.submit(jobs[1])
        run.process_next(timeout=0)
        assert runner.read_state(root / jobs[1])["status"] == "done"
        assert runner.read_state(root / jobs[0]) == before


def shared_timeout_can_retry():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        with patch.object(run, "public_head", side_effect=subprocess.TimeoutExpired("git fetch", 600)):
            run.process_next(timeout=0)
        for job in jobs:
            state = runner.read_state(root / job)
            assert state["status"] == "failed" and state["step"] == "publish", state
            assert state["publishRun"] == github.runs[0]["id"], state
            assert "publish" not in state["done"], state
        assert not run.waiting and run.submit(jobs[0])
        run.process_next(timeout=0)
        assert all(runner.read_state(root / job)["status"] == "done" for job in jobs)
        assert len(dispatched(github, "pages.yml")) == 1


def failed_shared_run_keeps_link():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        github.script["pages.yml"] = [(0, "failure")]
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        for job in jobs:
            state = runner.read_state(root / job)
            assert state["status"] == "failed" and state["publishRun"] == github.runs[0]["id"], state
            assert "publish" not in state["done"], state
        assert run.submit(jobs[0])
        run.process_next(timeout=0)
        for job in jobs:
            state = runner.read_state(root / job)
            assert state["status"] == "done" and state["publishRun"] == github.runs[1]["id"], state
        assert len(dispatched(github, "pages.yml")) == 2
        assert filings() == 2


def red_then_retry():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=3)
        github = GitHub(data)
        github.result = "failure"
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        before = [runner.read_state(root / job) for job in jobs]
        assert github.opened == 1 and not github.merged
        assert all(state["step"] == "merge" and state["done"] == ["intake"] for state in before)
        assert all("synthetic browser gate" in state["error"] for state in before)
        commit_on(data, temp, "main")
        github.result = "success"
        assert run.submit(jobs[1]) and not run.submit(jobs[0])
        run.process_next(timeout=0)
        after = [runner.read_state(root / job) for job in jobs]
        for old, new in zip(before, after):
            assert new["status"] == "done"
            assert (new["specimen"], new["approval"], new["pr"]) == (old["specimen"], old["approval"], old["pr"])
            assert new["prHead"] != old["prHead"]
        assert github.opened == 2 and len(dispatched(github, "pages.yml")) == 1
        assert github.merged[0] == before[0]["pr"]
        assert git("--git-dir", data, "show", "main:foreign.txt") == "main"
        assert len(git("--git-dir", photos, "ls-tree", "--name-only", "main").splitlines()) == 4


def twice_red_stops():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        github.result = "failure"
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        first = runner.read_state(root / jobs[0])
        assert run.submit(jobs[1])
        run.process_next(timeout=0)
        second = runner.read_state(root / jobs[0])
        assert second["pr"] == first["pr"] and second["prHead"] != first["prHead"]
        assert "Zwei rote CI-Versuche" in second["error"] and "synthetic browser gate" in second["error"]
        github.result = "success"
        run.submit(jobs[0])
        run.process_next(timeout=0)
        stopped = runner.read_state(root / jobs[0])
        assert stopped["status"] == "failed" and stopped["prHead"] == second["prHead"]
        assert github.opened == 1 and not github.merged and not github.dispatched


def foreign_intake_head():
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        github.result = "failure"
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        state = runner.read_state(root / jobs[0])
        branch = github.pulls[state["pr"]]["branch"]
        head = state["prHead"]
        tree = git("--git-dir", data, "rev-parse", head + "^{tree}")
        foreign = git("--git-dir", data, "commit-tree", tree, "-p", head, "-m", "outside the runner")
        git("--git-dir", data, "update-ref", "refs/heads/" + branch, foreign)
        github.result = "success"
        run.submit(jobs[0])
        run.process_next(timeout=0)
        failed = runner.read_state(root / jobs[0])
        assert failed["status"] == "failed" and "fremden Stand" in failed["error"]
        assert git("--git-dir", data, "rev-parse", branch) == foreign
        assert filings() == 2
        assert not github.merged


def consolidate_single(foreign=False):
    with TemporaryDirectory() as temp:
        root, data, photos, jobs, _items = setup(temp, count=2)
        github = GitHub(data)
        github.result = "failure"
        run = make(root, github, data, photos)
        run.submit(jobs[0])
        run.process_next(timeout=0)
        old = runner.read_state(root / jobs[0])
        branch = "intake/" + old["specimen"]
        if foreign:
            commit_on(data, temp, branch)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        assert github.pulls[old["pr"]]["state"] == "open", "a red batch cannot retire an individual PR"
        github.result = "success"
        assert run.submit(jobs[1])
        run.process_next(timeout=0)
        first, second = [runner.read_state(root / job) for job in jobs]
        assert first["status"] == second["status"] == "done"
        assert first["specimen"] == old["specimen"] and first["approval"] == old["approval"]
        assert first["pr"] == second["pr"] != old["pr"]
        assert github.pulls[old["pr"]]["superseded"] == first["pr"]
        assert bool(git("--git-dir", data, "branch", "--list", branch)) == foreign
        assert len(dispatched(github, "pages.yml")) == 1


def gate_refuses_one():
    with TemporaryDirectory() as temp, patch.dict(os.environ, {"FAKE_BAD_SPEC": "SPEC-0002"}):
        root, data, photos, jobs, items = setup(temp, count=3)
        github = GitHub(data)
        run = make(root, github, data, photos)
        run.night_round(lambda: jobs)
        run.process_next(timeout=0)
        rejected = runner.read_state(root / jobs[1])
        assert rejected["batchExcluded"] and "Synthetic specimen gate failure" in rejected["error"]
        assert not runner.assignment_lock(rejected)
        assert [row["itemId"] for row in social_on(data, "main")] == [items[0], items[2]]
        assert github.opened == 2


def main():
    ten_photos()
    red_then_retry()
    twice_red_stops()
    foreign_intake_head()
    consolidate_single()
    consolidate_single(foreign=True)
    # the single filing and the batch's refiling in one second are one commit, already on main (CI, #679)
    with patch.dict(os.environ, {"GIT_AUTHOR_DATE": "2026-11-30T03:00:00Z", "GIT_COMMITTER_DATE": "2026-11-30T03:00:00Z"}):
        consolidate_single()
    gate_refuses_one()
    partial_and_restart()
    reused_and_button()
    interrupted_dispatch_and_results()
    resumes_after_restart()
    wrong_artifact_and_foreign_branch()
    refused_and_public_check()
    public_reconciliation()
    stale_public_copy()
    automatic_retry()
    empty_publication_retry()
    empty_publication_retry(superseded=True)
    excluded_job_keeps_new_batch()
    shared_timeout_can_retry()
    failed_shared_run_keeps_link()
    print("night batch: all checks passed")


if __name__ == "__main__":
    main()
