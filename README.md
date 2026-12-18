<p align="center">
  <a href="https://faceonlive.com/?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app"><img src="https://raw.githubusercontent.com/FaceOnLive/.github/main/profile/assets/faceonlive-banner.svg" alt="FaceOnLive" width="288" height="100"></a>
</p>

<p align="center">
  <a href="https://solutions.faceonlive.si/docs?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app#clients"><b>Read the docs</b></a> ·
  <a href="https://huggingface.co/FaceOnLive"><b>Try live demos</b></a> ·
  <a href="https://solutions.faceonlive.si/?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app"><b>Get a trial</b></a> ·
  <a href="https://faceonlive.com/contacts/?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app"><b>Talk to us</b></a>
</p>

# eKYC reference app: ID document + selfie verification flow (open source)

A small, readable **eKYC onboarding flow** you can run, read and adapt: the user uploads an ID document and a selfie, and the app **reads the document, checks it is genuine, checks the selfie is a live person and matches the selfie to the ID portrait**, showing each step and a final pass/fail decision. It is a starting point for KYC onboarding, not a finished product.

## The flow

| Step | Identity Hub call | Passes when |
|---|---|---|
| 1. Read the ID document | `POST /documents/read` | the document is recognized |
| 2. Check the document is genuine | `POST /documents/liveness` | decision is `genuine` (not a screen replay, printed copy or portrait swap) |
| 3. Check the selfie is a live person | `POST /face/liveness` | decision is `live` |
| 4. Match selfie to ID portrait | `POST /face/compare` | decision is `match` |

The whole decision logic is one short file, [`app/flow.py`](app/flow.py). Change the policy there: require more checks, route near-misses to manual review, add age checks.

## Run it

You need a running Identity Hub and an API key (see [Get the FaceOnLive Identity Hub](#get-the-faceonlive-identity-hub)).

```bash
git clone https://github.com/FaceOnLive/ekyc-reference-app
cd ekyc-reference-app
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export FACEONLIVE_URL=http://127.0.0.1:8090 FACEONLIVE_API_KEY=your-key
uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000, upload an ID front (and back if it has one) and a selfie.

With Docker: copy `.env.example` to `.env`, fill it in, then `docker compose up --build` (see the notes in [`docker-compose.yml`](docker-compose.yml) about reaching the hub from a container).

## API

`POST /api/kyc` (multipart: `document_front`, `selfie`, optional `document_back`) returns:

```json
{
  "decision": "pass",
  "reasons": [],
  "steps": [{"name": "document_read", "title": "Read the ID document", "passed": true, "detail": "...", "data": {}}]
}
```

Images are forwarded to your hub and are not stored by this app. Personal data in document fields is masked unless your hub API key allows PII. Set `REQUIRE_DOCUMENT_LIVENESS=false` to skip step 2.

## Before you go live

This is a reference app: it has **no sign-in, no rate limiting and no audit log**. Put it behind your own authentication, add consent and retention handling for biometric data, and keep a manual-review path for people who fail an automated check. See [kyc-guides](https://github.com/FaceOnLive/kyc-guides) for background.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                     # 8 offline tests against a fake hub
HUB_URL=... HUB_KEY=... HUB_DOC=id_front.jpg HUB_SELFIE=selfie.jpg pytest   # adds a live end-to-end test
```

## FAQ

**How do I build an eKYC flow with ID verification and a selfie?**
Run the four checks in this order: read the document, check it is genuine, check the selfie is live, match the faces. This repo does exactly that and shows the result of each step.

**What does the document liveness check catch?**
Screen replays, printed or photocopied IDs and a swapped portrait. It is a visual authenticity check, not a lookup against the issuing authority, so pair it with your own risk rules.

**Can I use my own thresholds?**
Yes. The hub applies sensible defaults and the client methods accept a `threshold`; edit `app/flow.py` to change them or the overall policy.

**Does it work offline / on my own servers?**
The Identity Hub runs on your own servers, so documents and selfies stay in your infrastructure. The app only talks to the hub URL you configure.

## Related repositories

| Need | Repository |
|---|---|
| Read ID cards, passports and driver licenses (OCR, MRZ) | [ID-Card-Passport-Recognition-SDK-Linux](https://github.com/FaceOnLive/ID-Card-Passport-Recognition-SDK-Linux) |
| Face liveness / anti-spoofing | [Face-Liveness-Detection-SDK-Linux](https://github.com/FaceOnLive/Face-Liveness-Detection-SDK-Linux) |
| Face recognition and 1:N search | [Face-Recognition-SDK-Linux](https://github.com/FaceOnLive/Face-Recognition-SDK-Linux) |
| ID document liveness and forensics | [ID-Document-Liveness-Detection-SDK-Linux](https://github.com/FaceOnLive/ID-Document-Liveness-Detection-SDK-Linux) |
| Identity verification for AI agents (MCP) | [IDV-Agent](https://github.com/FaceOnLive/IDV-Agent) |
| Python client used here | [faceonlive-python](https://github.com/FaceOnLive/faceonlive-python) |
| MRZ parser | [mrz-parser](https://github.com/FaceOnLive/mrz-parser) |
| KYC guides | [kyc-guides](https://github.com/FaceOnLive/kyc-guides) |

## Get the FaceOnLive Identity Hub

This project talks to the FaceOnLive Identity Hub REST API (`/api/v1`), which ships with every FaceOnLive solution: face match, liveness, ID document reading and verification, and face search, running on your own servers.

- [Request a trial](https://solutions.faceonlive.si/?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app): describe what you are building and get a licensed solution to test.
- Prefer not to host anything? See the [hosted API option](https://solutions.faceonlive.si/hosted-api?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app).
- [Talk to us](https://faceonlive.com/contacts/?utm_source=github&utm_medium=readme&utm_campaign=ekyc-reference-app) about licensing and volume.
