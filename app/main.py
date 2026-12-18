"""eKYC reference app: upload an ID and a selfie, see each check and the final decision."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from faceonlive import FaceOnLive

from .flow import run_flow

STATIC = Path(__file__).parent / "static"
MAX_BYTES = 8 * 1024 * 1024


def make_hub() -> FaceOnLive:
    return FaceOnLive(os.environ.get("FACEONLIVE_URL", "http://127.0.0.1:8090"), os.environ.get("FACEONLIVE_API_KEY"), retries=2, timeout=90)


def create_app(hub: Optional[FaceOnLive] = None) -> FastAPI:
    app = FastAPI(title="eKYC reference app", docs_url="/api/docs", openapi_url="/api/openapi.json")
    state = {"hub": hub}

    def get_hub() -> FaceOnLive:
        if state["hub"] is None:
            state["hub"] = make_hub()
        return state["hub"]

    async def read(f: Optional[UploadFile], label: str, required: bool = True) -> Optional[bytes]:
        if f is None or not f.filename:
            if required:
                raise HTTPException(400, f"{label} is required")
            return None
        data = await f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"{label} is larger than {MAX_BYTES // 1024 // 1024} MB")
        if not data:
            raise HTTPException(400, f"{label} is empty")
        return data

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.post("/api/kyc")
    async def kyc(document_front: UploadFile = File(...), selfie: UploadFile = File(...), document_back: Optional[UploadFile] = File(None)):
        """Run the four checks. Images are sent to your hub and are not stored by this app."""
        front = await read(document_front, "document_front")
        face = await read(selfie, "selfie")
        back = await read(document_back, "document_back", required=False)
        require_dl = os.environ.get("REQUIRE_DOCUMENT_LIVENESS", "true").lower() != "false"
        return run_flow(get_hub(), front, face, back, require_document_liveness=require_dl)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
