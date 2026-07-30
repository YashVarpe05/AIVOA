# AIVOA Complaints API

FastAPI backend for conversational pharmaceutical complaint intake. The left-side
record is populated only through chat or document extraction; AI risk, root-cause,
CAPA, and duplicate outputs are explicitly provisional and require QA review.

## Run locally

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
docker compose up -d
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs`. To run without PostgreSQL, omit `.env`; the
application uses `sqlite:///./aivoa_demo.db`. To run without an LLM key, leave
`GROQ_API_KEY` empty. The deterministic fallback covers the complete demo workflow
and the response reports `mode: "demo"`.

## Groq model note

The assignment names `gemma2-9b-it`, but Groq
[retired that model on 8 October 2025](https://console.groq.com/docs/deprecations).
The default is `llama-3.3-70b-versatile`, the Groq-hosted context alternative
explicitly allowed by the assignment; it still uses only `GROQ_API_KEY`.
`GROQ_MODEL` remains configurable so a future Groq deprecation can be handled
without code changes.

## Frontend contract

- `GET /api/health`
- `POST /api/copilot/chat`
  - JSON: `{"session_id": "... optional ...", "message": "..."}`
- `POST /api/copilot/upload`
  - multipart: `file`, optional `session_id`, optional `message`
- `GET /api/sessions/{session_id}`
- `GET /api/sessions/{session_id}/messages`
- `GET /api/sessions/{session_id}/audit`
- `POST /api/complaints/{session_id}/save`
- `GET /api/complaints?limit=50&offset=0`

Chat, upload, and session state share this response shape:

```json
{
  "session_id": "...",
  "complaint": {},
  "assessment": {},
  "completeness": {},
  "duplicates": [],
  "changes": [],
  "assistant_message": "...",
  "trace": [],
  "mode": "demo"
}
```

## Explainable LangGraph flow

```text
route intent
  +-- log/edit/upload -> extract fields
  +-- review request ------------------+
                                        |
risk triage -> completeness -> duplicate check
-> investigation hypotheses/CAPA options -> response
```

Groq is used only for fact extraction. Exact identifiers found by deterministic
parsers take precedence, and all risk/CAPA logic remains inspectable. Every
field change stores before/after values, the triggering instruction, actor, and
workflow trace. Uploaded source bytes, extracted text, and SHA-256 are retained.

The controlled complaint JSON includes the complete demonstrated intake context:
complaint source, customer, product strength/API grade, batch, affected quantity
and unit, container count and packaging, manufacturing/expiry/retest dates,
originating site/block, and impacted non-product materials. The assessment also
returns a source-faithful complaint summary, completeness result, duplicate
candidates, provisional risk, root-cause hypotheses, and CAPA options. Natural
language edits are patches: fields omitted by the correction are preserved, then
the summary, risk, completeness, duplicate check, and recommendations are
recomputed.

This prototype demonstrates suitable controls but does **not** claim 21 CFR Part
11 validation, GMP validation, recall authority, or autonomous batch disposition.

## Tests

```powershell
python -m pytest
ruff check app tests
```
