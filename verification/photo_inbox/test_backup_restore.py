"""Restore a synthetic inbox from a tar snapshot with workers and network access disabled."""
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import create_app, read_job
from posting import order_folder, read_order, write_json
from runner import WORK, NIGHT, read_night, read_state, write_state
from test_app import ITEMS, jpeg, post


def drill(root):
    source, backup, restored = (root / name for name in ("source", "snapshot.tar", "isolated"))
    with patch("socket.socket.connect", side_effect=AssertionError("network disabled")), \
         patch("socket.socket.connect_ex", side_effect=AssertionError("network disabled")):
        client = create_app(source, schedule=False).test_client()
        image = jpeg((20, 90, 140), size=(48, 64))
        job_id = post(client, image).json["id"]
        job = source / job_id
        approval = {"itemId": ITEMS["online"], "corners": [[1, 1], [46, 1], [46, 62], [1, 62]],
                    "cornersApprovedAt": "2026-12-07T10:00:00Z"}
        write_json(job / "job.json", dict(read_job(job), **approval))
        batch = "a" * 32
        write_state(job, {"status": "failed", "batch": batch, "approval": approval, "done": ["intake"]})
        batch_dir = source / WORK / "night-batches" / batch
        batch_dir.mkdir(parents=True)
        write_state(batch_dir, {"jobs": [job_id], "status": "failed", "publishRun": 17})
        nightly = {"at": "2026-12-07T03:00:00Z", "jobs": [job_id]}
        write_json(source / WORK / NIGHT, nightly)
        specimen = "SPEC-0901"
        order = order_folder(source, specimen)
        order.mkdir()
        frozen = {"status": "scheduled", "draft": "synthetic-draft", "accounts": ["test-account"]}
        write_json(order / "order.json", frozen)
        (order / "post.jpg").write_bytes(image)

        with tarfile.open(backup, "w") as archive:
            archive.add(source, arcname=".")
        restored.mkdir()
        with tarfile.open(backup) as archive:
            archive.extractall(restored, filter="data")

        def inventory(directory):
            return {path.relative_to(directory): path.read_bytes()
                    for path in directory.rglob("*") if path.is_file()}

        assert inventory(restored) == inventory(source)
        reader = create_app(restored, schedule=False).test_client()
        jobs = reader.get("/jobs").json
        assert jobs["intake"] is False
        assert [row["id"] for row in jobs["jobs"]] == [job_id]
        assert read_job(restored / job_id)["corners"] == approval["corners"]
        assert read_state(restored / job_id)["approval"] == approval
        assert read_state(restored / job_id)["done"] == ["intake"]
        assert read_state(restored / batch_dir.relative_to(source))["publishRun"] == 17
        assert read_night(restored) == nightly
        assert read_order(restored, specimen) == frozen
        assert (order_folder(restored, specimen) / "post.jpg").read_bytes() == image
        assert inventory(restored) == inventory(source)


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        drill(Path(temporary))
    print("isolated restore: raw bytes, approvals, job and batch checkpoints, nightly record and frozen order intact")

