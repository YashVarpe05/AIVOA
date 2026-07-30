# AIVOA Implementation and Interview Guide

## A 60-second explanation

> AIVOA Complaints converts a natural-language report or an uploaded PDF, EML, or TXT file into a structured pharmaceutical complaint. The React form is deliberately read-only, so all field changes come through the copilot and remain traceable. Redux holds the frontend workspace and sends chat, upload, and save requests to FastAPI. The backend stores the session and source, then runs an explicit LangGraph: route the intent, extract a patch, assess provisional risk, check completeness, compare saved complaints, suggest investigation and CAPA options, and compose a QA hand-off. Groq can perform structured fact extraction, while deterministic parsing preserves exact identifiers and provides a disclosed fallback. SQLAlchemy persists the conversation, source document, field-level audit events, workflow trace, and deliberately saved QA draft. Nothing is auto-approved, auto-linked, released, recalled, or treated as a confirmed root cause.

## End-to-end implementation in plain language

### 1. The copilot is the only input surface

`frontend/src/components/ChatComposer.tsx` accepts a message or PDF, EML, or TXT attachment. `frontend/src/components/ComplaintForm.tsx` renders read-only controls, and `frontend/src/components/RecordField.tsx` marks fields updated by the latest response.

`frontend/src/App.tsx` handles three user actions:

- Send a message.
- Upload a document.
- Save the current complaint for QA review.

### 2. Redux owns the workspace

`frontend/src/features/complaint/complaintSlice.ts` defines:

- `submitPrompt`
- `submitDocument`
- `persistComplaint`

The returned session ID is retained for later corrections. `applyResponse` replaces the complaint and decision-support view together, records changed fields, appends the assistant reply, and updates the visible runtime mode and trace.

### 3. The frontend API adapter translates schemas

`frontend/src/features/complaint/api.ts` calls:

- `POST /api/copilot/chat`
- `POST /api/copilot/upload`
- `POST /api/complaints/{session_id}/save`

It also maps backend names to UI names, for example:

| Backend | Frontend |
|---|---|
| `received_via` | `source_channel` |
| `contact_person` | `contact_name` |
| `product_strength` | `strength` |
| `grade` | `pharmacopeial_grade` |
| `complaint_category` | `defect_category` |
| `pack_size` and `packaging_type` | `pack_details` |

### 4. FastAPI validates transport data

`backend/app/main.py` defines the HTTP contract. `backend/app/schemas.py` supplies Pydantic request, patch, response, risk, completeness, duplicate, change, and trace models. Invalid or oversized upload requests are rejected before the complaint workflow runs.

### 5. The service coordinates one transaction

`backend/app/services.py`:

1. Creates or loads the copilot session.
2. Stores the user message.
3. Parses and stores an uploaded source when present.
4. Invokes LangGraph with the current complaint and saved complaints.
5. Stores the updated complaint, decision support, trace, and assistant message.
6. Adds one audit event per changed field and a workflow-completed event.

The database context in `backend/app/db.py` commits on success and rolls back on an exception.

### 6. Extraction returns a patch, not a replacement

`backend/app/ai/extraction.py` produces `ComplaintPatch`, whose fields are all optional. `apply_patch` in `backend/app/ai/decision_support.py` applies only non-null fields. This is why “change the batch and quantity” preserves product, customer, dates, and description.

When Groq is enabled:

1. The deterministic parser extracts known exact facts.
2. Groq returns structured JSON matching `ComplaintPatch`.
3. Pydantic validates it.
4. Deterministic, source-confirmed values override model values.

When Groq is disabled, mode is `demo`. When Groq fails after being enabled, mode is `groq_fallback`.

### 7. LangGraph makes the workflow inspectable

`backend/app/ai/graph.py` compiles:

```text
START
  -> route_intent
  -> extract_fields, unless the request is review-only
  -> risk_triage
  -> completeness_check
  -> duplicate_check
  -> investigation_support
  -> compose_response
  -> END
```

Each node appends a `GraphTraceStep`. The trace is returned to the UI and stored in the workflow audit event.

### 8. Decision support is separate from extraction

`backend/app/ai/decision_support.py` contains visible rules for:

- Provisional Critical, Major, Minor, or Unknown severity
- Immediate containment and routing suggestions
- Completeness score and follow-up questions
- Duplicate candidate scoring
- Root-cause hypotheses and CAPA options

The LLM prompt explicitly excludes severity, recall, regulatory, and root-cause decisions.

### 9. Persistence distinguishes a session from a saved complaint

`backend/app/models.py` defines:

| Table | Purpose |
|---|---|
| `copilot_sessions` | Current working complaint and latest decision-support result |
| `chat_messages` | User and assistant conversation |
| `audit_events` | Source, field-change, workflow, and save events |
| `source_documents` | Filename, bytes, extracted text, SHA-256, and size |
| `complaints` | Deliberately saved, versioned QA-review draft |

`backend/app/repository.py` creates complaint numbers such as `CMP-2026-00001`. Re-saving the same session increments its version. Duplicate comparison uses saved complaints and excludes the active session.

## Key files to show

| File | What to explain |
|---|---|
| `frontend/src/App.tsx` | Event handlers and data flowing into record and copilot panes |
| `frontend/src/components/ChatComposer.tsx` | Prompt, drag/drop, extension, and 10 MB validation |
| `frontend/src/features/complaint/complaintSlice.ts` | Redux state, thunks, loading/errors, and atomic response application |
| `frontend/src/features/complaint/api.ts` | API routes and backend-to-frontend normalisation |
| `frontend/src/components/ComplaintForm.tsx` | Read-only controlled record |
| `frontend/src/components/ComplaintSections.tsx` | Exact demo fields plus progressive additional intake details |
| `frontend/src/components/RiskAssessmentPanel.tsx` | Provisional risk, completeness, duplicate, root-cause, and CAPA UI |
| `frontend/src/components/TraceBar.tsx` | Visible LangGraph progress |
| `backend/app/main.py` | FastAPI routes, validation, CORS, and response models |
| `backend/app/services.py` | End-to-end orchestration and audit creation |
| `backend/app/document_parser.py` | PDF, EML, TXT extraction and source hashing |
| `backend/app/ai/graph.py` | LangGraph state, branches, nodes, edges, and trace |
| `backend/app/ai/extraction.py` | Structured Groq extraction, deterministic precedence, and fallback |
| `backend/app/ai/decision_support.py` | Patch merge, risk, completeness, duplicates, root cause, and CAPA |
| `backend/app/schemas.py` | Shared validation contract and safety wording |
| `backend/app/models.py` | Database entities |
| `backend/app/repository.py` | Persistence, save/versioning, and duplicate-source queries |
| `backend/app/config.py` | Groq model, database, CORS, upload, and mode configuration |
| `backend/tests/test_api.py` | Log, edit, audit, save, version, and duplicate tests |
| `backend/tests/test_uploads.py` | PDF, EML, TXT, rejection, and post-upload edit tests |
| `backend/tests/test_extraction.py` | Spelling correction and provider-fallback tests |

## Likely interview questions

### Why use LangGraph instead of calling an LLM directly?

The workflow has several different responsibilities and only one is LLM extraction. LangGraph makes routing, extraction, risk, completeness, duplicate comparison, recommendations, and response composition individually testable and visible in a trace. It also supports a review-only branch that skips extraction.

### How does a correction preserve all other fields?

The extractor returns `ComplaintPatch`, not `ComplaintData`. Null or absent patch fields mean “preserve.” `apply_patch` loops over only non-null values, compares before and after, and produces explicit `FieldChange` entries.

### How do you reduce hallucinations?

- The Groq prompt allows only explicitly supplied facts.
- Pydantic rejects fields outside the schema.
- Structured JSON output is used at temperature zero.
- Exact deterministic identifiers override model values.
- Extraction is separated from risk and regulatory decision support.
- Missing facts remain missing and feed the completeness checker.
- The UI labels all decision support as provisional and requiring review.

This reduces risk but does not prove that every extraction is correct.

### What happens when Groq is unavailable?

If no key is configured, deterministic mode reports `demo`. If Groq is configured but times out, returns invalid output, or otherwise fails, the request continues with deterministic extraction and reports `groq_fallback`. The trace stores that fallback status and the audit event stores the reason.

### Why is the configured model not `gemma2-9b-it`?

Groq retired `gemma2-9b-it` on 8 October 2025. The project keeps Groq as the required provider and makes `GROQ_MODEL` configurable. Its submission default is `llama-3.3-70b-versatile`, the context alternative explicitly permitted by the assignment; only a Groq API key is used.

### Is the risk assessment generated by the LLM?

No. Groq is used only for extracting facts into a patch. `assess_risk` is explicit Python logic using the complaint facts. It returns a provisional recommendation, uncertainty, next action, and referral indicators for human review.

### How does completeness work?

Core fields receive weight two and recommended fields weight one. The checker reports a percentage, status, missing required and recommended fields, and up to five follow-up questions. Missing data does not block initial intake.

### How does duplicate detection work?

It is a transparent heuristic over saved complaint drafts:

- Same batch: 0.45
- Same product: 0.25
- Same category: 0.15
- Similar narrative: up to 0.15

A score of 0.55 or more is returned, with at most five candidates. The system does not auto-link or auto-close records.

### Why store both sessions and complaints?

A session is an evolving working draft with conversation and latest state. A complaint is created only when the user deliberately clicks `Commit to QMS Ledger`. In this prototype that action saves a draft requiring QA review; it is not approval or a validated electronic-signature event. This supports conversational edits without treating every partial message as a formal complaint record.

### Why JSON columns?

The complaint, assessment, completeness, trace, and duplicate structures evolve together and are validated by Pydantic. JSON keeps this prototype compact across SQLite and PostgreSQL. A production system could normalise heavily queried fields while retaining a versioned JSON snapshot.

### Is the audit trail immutable?

No. The prototype records detailed events, including before/after values and reasons, but it does not implement database immutability, cryptographic chaining, retention enforcement, electronic signatures, or Part 11 validation. Call it an audit history or audit-event record, not an immutable validated audit trail.

### Why SQLite when the assignment asks for PostgreSQL or MySQL?

PostgreSQL is the intended assignment database and is supplied in `backend/docker-compose.yml`. SQLite is only the zero-setup evaluator fallback when `DATABASE_URL` is absent. SQLAlchemy keeps the application code portable.

### How is an uploaded document handled?

The server validates its safe basename, extension, size, and non-empty content. It extracts embedded PDF text, the readable body of EML, or decoded TXT; caps extracted text at 60,000 characters; computes SHA-256; and stores source bytes and extracted text before invoking the graph.

### How would this scale beyond a prototype?

Move source files to encrypted object storage, put parsing and LLM work on a job queue, use managed PostgreSQL, add authenticated tenancy and row-level authorisation, version prompts and rules, add observability and evaluations, and introduce approved QMS workflows and validation evidence. None of those production controls are claimed in the current build.

## Small extensions to be ready to implement

### Add a new complaint field

For example, expose `medical_outcome`, which already exists in the backend schema:

1. Add it to `RawComplaint` and `ComplaintRecord`.
2. Map it in `normalizeComplaint`.
3. Render a read-only `RecordField`.
4. Add deterministic or Groq extraction guidance if needed.
5. Add an API test proving a correction preserves other fields.

### Add DOCX support

The reference screenshot mentions DOCX, but the current implementation supports only PDF, EML, and TXT.

1. Add `.docx` to `Settings.allowed_upload_extensions`.
2. Parse text with a safe DOCX library in `document_parser.py`.
3. Add `.docx` to `ChatComposer` validation and accept list.
4. Add upload success, empty content, oversized, and malformed-file tests.

### Change duplicate sensitivity

Adjust the weights or 0.55 threshold in `find_duplicates`, then add boundary tests. Explain the precision/recall trade-off and keep the reasons visible.

### Add a complaint list screen

Use the existing `GET /api/complaints?limit=50&offset=0` endpoint, add a Redux query/thunk, render the saved summary fields, and allow opening a session through `GET /api/sessions/{session_id}`. Do not imply that the current single-workspace prototype already provides this behavior.

### Add a review-only copilot question

Extend the phrases in `_route_intent`, write a routing test, and confirm the trace goes from `route_intent` directly to `risk_triage` without `extract_fields`. Examples include “show missing fields” or “summarise the current risk.”

### Add concurrency protection

The current save versions one row per session but does not implement optimistic locking. Add a version or updated-at precondition, reject stale writes, and test two competing updates.

## Truthful limitations

- Uploads support PDF, EML, and TXT only, with a 10 MB limit.
- PDF parsing extracts embedded text only. Scanned-image OCR is not implemented.
- Deterministic extraction is intentionally narrow and can miss unfamiliar products or phrasing.
- LLM extraction can still be wrong even with structured output and validation.
- Duplicate detection is heuristic, not semantic or validated, and considers up to 200 saved complaints.
- Root-cause and CAPA outputs are generic investigation starting points, not confirmed conclusions.
- Risk rules are prototype decision support, not a validated medical, PV, RA, recall, or batch-disposition engine.
- SQLite is the default zero-setup fallback; PostgreSQL must be configured for the intended database stack.
- Authentication, RBAC, tenancy, electronic signatures, approval workflows, immutable audit controls, encryption policy, malware scanning, retention, backups, and disaster recovery are not implemented.
- Uploaded source bytes are stored in the database in this prototype; production storage and privacy controls require a separate design.
- The project is not 21 CFR Part 11 validated, GMP validated, or certified compliant.
- No action is sent to a real ERP, LIMS, QMS, PV system, warehouse, customer, or regulator.

## Regulatory wording

Use:

- “AI-assisted draft”
- “Provisional risk recommendation”
- “Possible duplicate”
- “Root-cause hypothesis”
- “CAPA option”
- “Route to QA/PV/RA for review”
- “Recorded audit events”
- “Prototype controls”

Avoid:

- “The AI approved the complaint”
- “The root cause is…”
- “This is definitely a duplicate”
- “The system decided to recall or release”
- “Part 11 compliant/validated”
- “Immutable audit trail”
- “No human review is needed”

The safest closing statement is:

> The system organises evidence and provides explainable decision support. Authorised Quality, Pharmacovigilance, Regulatory, and batch-disposition roles retain final authority.
