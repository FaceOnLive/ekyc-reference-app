"""The eKYC decision flow, written as plain Python so you can read it and change it.

Steps: 1) read the ID document  2) check the document is genuine  3) check the selfie is a live person
       4) match the selfie to the portrait on the ID.
Each step is one Identity Hub call. The final decision is ``pass`` only if every step you require passed;
anything else is ``fail`` with the reasons, and a real product would route near-misses to manual review.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from faceonlive import FaceOnLive, FaceOnLiveError


@dataclass
class Step:
    name: str
    title: str
    passed: bool
    detail: str
    data: dict = field(default_factory=dict)
    skipped: bool = False

    def as_dict(self) -> dict:
        return {"name": self.name, "title": self.title, "passed": self.passed, "detail": self.detail, "skipped": self.skipped, "data": self.data}


def _safe(fn, *a, **kw) -> tuple[Optional[dict], Optional[str]]:
    try:
        return fn(*a, **kw), None
    except FaceOnLiveError as e:
        return None, f"{e.code}: {e.message}" + (f" ({e.engine} engine)" if e.engine else "")


def run_flow(hub: FaceOnLive, document_front: bytes, selfie: bytes, document_back: Optional[bytes] = None,
             *, require_document_liveness: bool = True) -> dict[str, Any]:
    steps: list[Step] = []

    doc, err = _safe(hub.document_read, document_front, document_back)
    if doc is None:
        steps.append(Step("document_read", "Read the ID document", False, err or "failed"))
    else:
        ok = doc.get("status") == "ok"
        detail = doc.get("document_name") or "document not recognised"
        steps.append(Step("document_read", "Read the ID document", ok, detail,
                          {"document_name": doc.get("document_name"), "fields": doc.get("fields", {}), "pii_redacted": doc.get("pii_redacted"),
                           "is_expired": doc.get("is_expired")}))

    if require_document_liveness:
        dl, err = _safe(hub.document_liveness, document_front)
        if dl is None:
            steps.append(Step("document_liveness", "Check the document is genuine", False, err or "failed"))
        else:
            flagged = ", ".join(dl.get("flagged") or [])
            steps.append(Step("document_liveness", "Check the document is genuine", dl.get("decision") == "genuine",
                              dl.get("decision", "?") + (f" (flagged: {flagged})" if flagged else ""),
                              {"scores": dl.get("scores"), "threshold": (dl.get("policy") or {}).get("threshold")}))
    else:
        steps.append(Step("document_liveness", "Check the document is genuine", True, "skipped by policy", skipped=True))

    sl, err = _safe(hub.face_liveness, selfie)
    if sl is None:
        steps.append(Step("selfie_liveness", "Check the selfie is a live person", False, err or "failed"))
    else:
        steps.append(Step("selfie_liveness", "Check the selfie is a live person", sl.get("decision") == "live",
                          f"{sl.get('decision')} (score {sl.get('score')})", {"score": sl.get("score"), "threshold": (sl.get("policy") or {}).get("threshold")}))

    # the portrait on the ID is the second image: use the document photo itself
    fm, err = _safe(hub.face_compare, selfie, document_front)
    if fm is None:
        steps.append(Step("face_match", "Match the selfie to the ID portrait", False, err or "failed"))
    else:
        steps.append(Step("face_match", "Match the selfie to the ID portrait", fm.get("decision") == "match",
                          f"{fm.get('decision')} (similarity {fm.get('similarity')})", {"similarity": fm.get("similarity"), "threshold": (fm.get("policy") or {}).get("threshold")}))

    failed = [s for s in steps if not s.passed]
    return {"decision": "pass" if not failed else "fail",
            "reasons": [f"{s.title}: {s.detail}" for s in failed],
            "steps": [s.as_dict() for s in steps]}
