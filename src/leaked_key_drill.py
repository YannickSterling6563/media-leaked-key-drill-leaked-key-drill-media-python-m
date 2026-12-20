"""Media-service leaked-key drill with a small, typed Infrai client."""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Mapping[str, Any], status: int):
        super().__init__(code)
        self.code, self.detail, self.status = code, detail, status


@dataclass(frozen=True)
class MediaAsset:
    asset_id: str
    creator_id: str
    source: str


@dataclass(frozen=True)
class ProcessingJob:
    job_id: str
    asset_id: str
    state: str


@dataclass(frozen=True)
class CreatorDelivery:
    creator_id: str
    asset_id: str
    state: str


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1", transport: Callable[..., Any] | None = None):
        self.key = key
        self.base_url = base_url.rstrip("/")
        self._transport = transport or urlopen

    def request(self, method: str, path: str, body: Mapping[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode()
        request = Request(self.base_url + path, data=payload, method=method, headers={
            "Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        for attempt in range(4):
            try:
                with self._transport(request, timeout=20) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except HTTPError as exc:
                status = exc.code
                envelope = json.loads(exc.read().decode())
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue
            if status == 429:
                if attempt == 3:
                    raise InfraiError("RATE_LIMITED", envelope.get("error", {}), status)
                retry_after = envelope.get("metadata", {}).get("retry_after", 2**attempt)
                time.sleep(float(retry_after))
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("request did not complete")

    def suspected_compromise(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/account/keys/suspected_compromise/{key_id}", {"confirmed_leak": True, "auto_rotate": False})

    def create_key(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/account/keys/create", {"name": name, "idempotency_key": name})

    def rotate_key(self, key_id: str) -> dict[str, Any]:
        return self.request("POST", f"/account/keys/rotate/{key_id}", {"grace_hours": 1, "idempotency_key": f"rotate-{key_id}"})

    def revoke_key(self, key_id: str) -> dict[str, Any]:
        return self.request("DELETE", f"/account/keys/revoke/{key_id}")

    def search_logs(self, query: str) -> dict[str, Any]:
        return self.request("GET", "/logs/search?" + urlencode({"q": query}))


def run_drill(client: InfraiClient, leaked_key_id: str) -> dict[str, Any]:
    """Report the leak, rotate a disposable key, then confirm the blast radius."""
    client.suspected_compromise(leaked_key_id)
    temporary = client.create_key("media-drill-temporary")
    temporary_id = temporary["data"]["id"]
    rotation = client.rotate_key(temporary_id)
    client.revoke_key(temporary_id)
    logs = client.search_logs("media leaked api key response")
    return {"reported": True, "rotated": rotation["ok"], "confirmed": logs["ok"], "temporary_key_id": temporary_id}


def media_workflow(asset: MediaAsset) -> tuple[ProcessingJob, CreatorDelivery]:
    job = ProcessingJob(f"job-{asset.asset_id}", asset.asset_id, "queued")
    return job, CreatorDelivery(asset.creator_id, asset.asset_id, "ready")


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    leaked_key_id = os.environ["INFRAI_LEAKED_KEY_ID"]
    result = run_drill(InfraiClient(key), leaked_key_id)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
