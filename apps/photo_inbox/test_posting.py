"""Uploader errors identify the request, including a missing route on an old build (#741); a photo that
changes printing sends no account the old caption, also in a partly sent order (#1469)."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import posting
import swaps
from posting import Uploader, UploaderError


class UploaderErrors(unittest.TestCase):
    def test_request_context(self):
        uploader = Uploader("https://uploader.test", "private-key")
        cases = (
            ("media", (b"private-jpeg",), "POST /api/v1/media",
             HTTPError("https://uploader.test/api/v1/media", 404, "Not Found", {},
                       BytesIO(b"<pre>Cannot POST /api/v1/media</pre>")), "HTTP 404"),
            ("upload", ({"caption": "private-caption"},), "POST /api/v1/upload",
             HTTPError("https://uploader.test/api/v1/upload", 400, "Bad Request", {},
                       BytesIO(b'{"error":"Konto fehlt"}')), "HTTP 400: Konto fehlt"),
            ("job", ("job-1",), "GET /api/v1/jobs/job-1",
             HTTPError("https://uploader.test/api/v1/jobs/job-1", 404, "Not Found", {},
                       BytesIO(b'{"error":"Job nicht gefunden"}')), "HTTP 404: Job nicht gefunden"),
            ("accounts", (), "GET /api/v1/accounts", URLError("offline"), "nicht erreichbar"),
        )
        for method, args, context, error, detail in cases:
            with self.subTest(method=method), patch.object(posting.OPENER, "open", side_effect=error):
                with self.assertRaises(UploaderError) as caught:
                    getattr(uploader, method)(*args)
                message = str(caught.exception)
                self.assertIn(context, message)
                self.assertIn(detail, message)
                for private in ("private-key", "private-jpeg", "private-caption", "<pre>"):
                    self.assertNotIn(private, message)


    def test_a_redirect_never_receives_the_key(self):
        seen = []

        class Server(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response(302)
                self.send_header("Location", "/elsewhere")
                self.end_headers()

            def log_message(self, *_args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with self.assertRaisesRegex(UploaderError, "HTTP 302"):
                Uploader(f"http://127.0.0.1:{server.server_port}", "private-key").accounts()
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(seen, ["/api/v1/accounts"])


class FakeUploader:
    """Deduplicates on clientRef as the real one does; `new` lists only requests that created a job."""

    def __init__(self):
        self.jobs, self.by_ref, self.new, self.followed = {}, {}, [], []

    def media(self, jpeg):
        return "https://uploader.test/media/1.jpg"

    def upload(self, body):
        if body["clientRef"] not in self.by_ref:
            job = {"id": f"job-{len(self.jobs) + 1}", "status": "queued"}
            self.jobs[job["id"]] = job
            self.by_ref[body["clientRef"]] = job
            self.new.append(body)
        return self.by_ref[body["clientRef"]]

    def job(self, job_id):
        self.followed.append(job_id)
        return self.jobs[job_id]


class StaleAssignment(unittest.TestCase):
    """The approved printing was A; the photo now belongs to B, or the catalogue cannot say."""

    MOVED = staticmethod(lambda: {"SPEC-0100": "item-b"})

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.uploader = FakeUploader()

    def order(self, **targets):
        folder = self.root / posting.POSTS / "SPEC-0100"
        folder.mkdir(parents=True)
        (folder / "post.jpg").write_bytes(b"jpeg")
        order = {"specimen": "SPEC-0100", "itemId": "item-a", "id": "abc", "dueAt": "2026-01-01T00:00:00+00:00",
                 "caption": "Caption A", "images": [{"file": "post.jpg", "alt": "Alt A"}],
                 "targets": {account: dict({"attempt": 1}, **target) for account, target in targets.items()}}
        posting.write_json(folder / "order.json", order)
        return folder / "order.json"

    def targets(self, path):
        return json.loads(path.read_text(encoding="utf-8"))["targets"]

    def test_mixed_targets_send_nothing_stale(self):
        path = self.order(ig={"status": "published", "jobId": "job-0", "permalink": "https://p/1"},
                          fb={"status": "pending"})
        posting.tick(self.root, self.uploader, assignments=self.MOVED)
        targets = self.targets(path)
        self.assertEqual(self.uploader.new, [], "the untouched account never gets A's caption")
        self.assertEqual(targets["ig"]["permalink"], "https://p/1", "the published account keeps its history")
        self.assertIn("neue Freigabe", targets["fb"]["problem"])
        self.assertNotIn("tried", targets["fb"], "held, not sent: it can still be taken back")
        posting.tick(self.root, self.uploader, assignments=lambda: {"SPEC-0100": "item-a"})
        self.assertEqual(len(self.uploader.new), 1, "the printing restored, the held account goes out")
        self.assertNotIn("problem", self.targets(path)["fb"])

    def test_retry_after_failure_waits_for_the_printing(self):
        path = self.order(ig={"status": "published", "jobId": "job-0"}, fb={"status": "failed", "jobId": "job-x"})
        posting.retry_target(self.root, "SPEC-0100", "fb")
        posting.tick(self.root, self.uploader, assignments=self.MOVED)
        self.assertEqual(self.uploader.new, [], "a new attempt is a new send")
        self.assertEqual(self.targets(path)["fb"]["attempt"], 2)

    def test_unavailable_catalogue_holds_new_sends_and_follows_running_ones(self):
        self.uploader.jobs["job-7"] = {"id": "job-7", "status": "published", "permalink": "https://p/7"}
        path = self.order(ig={"status": "processing", "jobId": "job-7"}, fb={"status": "pending"})
        for unreadable in (lambda: None, lambda: (_ for _ in ()).throw(OSError("pull in progress"))):
            posting.tick(self.root, self.uploader, assignments=unreadable)
        targets = self.targets(path)
        self.assertEqual(self.uploader.new, [])
        self.assertEqual(targets["ig"]["status"], "published", "a running job is still followed")
        self.assertIn("Katalog", targets["fb"]["problem"])
        self.assertTrue(path.is_file(), "an unreadable catalogue withdraws nothing")

    def test_a_new_photo_takes_only_an_unsent_post_along(self):
        done, gone, plain = {"status": "published"}, {"status": "failed", "tried": True}, {"status": "pending"}
        cases = (("planned", (plain, plain)), ("sending", (plain, dict(plain, tried=True))), ("sending", (done, plain)),
                 ("sending", (gone, {"status": "queued"})), ("failed", (gone, gone)), ("partial", (done, gone)),
                 ("posted", (done, done)))
        for state, targets in cases:
            with self.subTest(state=state, targets=targets):
                path = self.order(**{f"a{number}": target for number, target in enumerate(targets)})
                self.assertEqual(posting.order_state(posting.read_order(self.root, "SPEC-0100")), state)
                swaps.hold(self.root, "SPEC-0100", "job")
                self.assertEqual(path.exists(), state not in ("planned", "failed"))
                swaps.release(self.root, "SPEC-0100")
                self.assertFalse(swaps.held_orders(self.root), "a passed time is dropped, never sent late")
                self.assertEqual(path.exists(), state not in ("planned", "failed"))
                shutil.rmtree(path.parent, ignore_errors=True)

    def test_restart_between_accounts_reconciles_and_holds(self):
        ref = "snoredex:SPEC-0100:abc:fb:1"
        self.uploader.upload({"clientRef": ref})  # fb reached the uploader; the inbox stopped before recording it
        self.uploader.new.clear()
        path = self.order(ig={"status": "published", "jobId": "job-0"}, fb={"status": "pending", "tried": True},
                          threads={"status": "pending"})
        posting.tick(self.root, self.uploader, assignments=self.MOVED)
        targets = self.targets(path)
        self.assertEqual(self.uploader.new, [], "no new job: fb finds its own, threads is held")
        self.assertEqual(targets["fb"]["jobId"], "job-1", "the uncertain send is reconciled by its clientRef")
        self.assertIn("neue Freigabe", targets["threads"]["problem"])


if __name__ == "__main__":
    unittest.main()
