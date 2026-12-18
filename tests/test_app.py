import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from faceonlive import FaceOnLiveError


class FakeHub:
    """A stand-in for the Identity Hub client with canned answers."""

    def __init__(self, **over):
        self.over = over
        self.calls = []

    def _ans(self, name, default):
        self.calls.append(name)
        v = self.over.get(name, default)
        if isinstance(v, Exception):
            raise v
        return v

    def document_read(self, front, back=None, **kw):
        return self._ans("document_read", {"status": "ok", "document_name": "Test ID", "fields": {"a": "b"}, "pii_redacted": True})

    def document_liveness(self, image, **kw):
        return self._ans("document_liveness", {"decision": "genuine", "flagged": [], "scores": {}, "policy": {"threshold": 0.5}})

    def face_liveness(self, image, **kw):
        return self._ans("face_liveness", {"decision": "live", "score": 0.99, "policy": {"threshold": 0.7}})

    def face_compare(self, a, b, **kw):
        return self._ans("face_compare", {"decision": "match", "similarity": 0.95, "policy": {"threshold": 0.67}})


def post(client, **files):
    payload = {k: (f"{k}.jpg", b"x", "image/jpeg") for k in ("document_front", "selfie") if k not in files}
    payload.update(files)
    return client.post("/api/kyc", files=payload)


def test_all_checks_pass():
    hub = FakeHub()
    r = post(TestClient(create_app(hub)))
    body = r.json()
    assert r.status_code == 200 and body["decision"] == "pass" and body["reasons"] == []
    assert [s["name"] for s in body["steps"]] == ["document_read", "document_liveness", "selfie_liveness", "face_match"]
    assert hub.calls == ["document_read", "document_liveness", "face_liveness", "face_compare"]


def test_spoofed_selfie_fails_with_reason():
    hub = FakeHub(face_liveness={"decision": "spoof", "score": 0.1, "policy": {"threshold": 0.7}})
    body = post(TestClient(create_app(hub))).json()
    assert body["decision"] == "fail" and any("live person" in r for r in body["reasons"])


def test_suspected_document_fails():
    hub = FakeHub(document_liveness={"decision": "suspected_attack", "flagged": ["screen_replay"], "scores": {}, "policy": {}})
    body = post(TestClient(create_app(hub))).json()
    assert body["decision"] == "fail" and "screen_replay" in " ".join(body["reasons"])


def test_no_match_fails():
    hub = FakeHub(face_compare={"decision": "no_match", "similarity": 0.2, "policy": {"threshold": 0.67}})
    assert post(TestClient(create_app(hub))).json()["decision"] == "fail"


def test_engine_error_is_a_failed_step_not_a_crash():
    hub = FakeHub(face_liveness=FaceOnLiveError("engine timed out", status=503, code="engine_unavailable", engine="liveness"))
    body = post(TestClient(create_app(hub))).json()
    step = next(s for s in body["steps"] if s["name"] == "selfie_liveness")
    assert body["decision"] == "fail" and not step["passed"] and "engine_unavailable" in step["detail"]


def test_document_liveness_can_be_skipped_by_policy(monkeypatch):
    monkeypatch.setenv("REQUIRE_DOCUMENT_LIVENESS", "false")
    hub = FakeHub()
    body = post(TestClient(create_app(hub))).json()
    assert body["decision"] == "pass" and "document_liveness" not in hub.calls
    assert next(s for s in body["steps"] if s["name"] == "document_liveness")["skipped"]


def test_validation_errors():
    c = TestClient(create_app(FakeHub()))
    assert c.post("/api/kyc", files={"selfie": ("s.jpg", b"x", "image/jpeg")}).status_code == 422
    assert post(c, selfie=("s.jpg", b"", "image/jpeg")).status_code == 400


def test_static_page_and_health():
    c = TestClient(create_app(FakeHub()))
    assert c.get("/healthz").json() == {"status": "ok"}
    assert "eKYC reference app" in c.get("/").text and c.get("/static/app.js").status_code == 200


LIVE = os.environ.get("HUB_URL") and os.environ.get("HUB_KEY") and os.environ.get("HUB_DOC") and os.environ.get("HUB_SELFIE")


@pytest.mark.skipif(not LIVE, reason="set HUB_URL, HUB_KEY, HUB_DOC, HUB_SELFIE for the live test")
def test_live_end_to_end():
    from faceonlive import FaceOnLive
    hub = FaceOnLive(os.environ["HUB_URL"], os.environ["HUB_KEY"], retries=2, timeout=90)
    with open(os.environ["HUB_DOC"], "rb") as d, open(os.environ["HUB_SELFIE"], "rb") as s:
        body = TestClient(create_app(hub)).post("/api/kyc", files={"document_front": ("d.jpg", d.read(), "image/jpeg"), "selfie": ("s.jpg", s.read(), "image/jpeg")}).json()
    assert body["decision"] == "pass", body
