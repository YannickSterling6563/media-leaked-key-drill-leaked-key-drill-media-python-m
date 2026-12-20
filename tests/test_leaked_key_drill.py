import json

from src.leaked_key_drill import InfraiClient, MediaAsset, media_workflow, run_drill


class Reply:
    def __init__(self, value):
        self.status = 200
        self.value = value

    def read(self):
        return json.dumps(self.value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_drill_reports_rotates_confirms_and_keeps_media_state():
    calls = []

    def transport(request, timeout):
        calls.append((request.method, request.full_url, request.data))
        if request.full_url.endswith("/account/keys/create"):
            return Reply({"ok": True, "data": {"id": "temporary-1"}, "error": None, "metadata": {}})
        if "/logs/search" in request.full_url:
            return Reply({"ok": True, "data": {"matches": 2}, "error": None, "metadata": {}})
        return Reply({"ok": True, "data": {}, "error": None, "metadata": {}})

    result = run_drill(InfraiClient("from-env", transport=transport), "leaked-7")
    job, delivery = media_workflow(MediaAsset("asset-3", "creator-9", "ingest://source"))
    assert result == {"reported": True, "rotated": True, "confirmed": True, "temporary_key_id": "temporary-1"}
    assert [call[0] for call in calls] == ["POST", "POST", "POST", "DELETE", "GET"]
    assert job.state == "queued" and delivery.state == "ready"
