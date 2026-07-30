# AIVOA Submission Demo Runbooks

Record two separate videos. Aim for 7–8 minutes each so there is time to pause on important results without exceeding the requested 5–10 minute range.

## Before recording

- Start the FastAPI backend from `backend`:

  ```powershell
  .\.venv\Scripts\Activate.ps1
  uvicorn app.main:app --reload
  ```

- Start the React frontend from `frontend`:

  ```powershell
  npm run dev
  ```

- Open `http://localhost:5173` and verify `http://localhost:8000/api/health`.
- Keep `output/pdf/metformin-api-customer-complaint.pdf` ready in the file picker.
- Do not expose an API key, `.env` file, email, or other secret while recording.
- The model badge is truthful runtime evidence:

  - `Groq`: Groq extraction succeeded.
  - `Groq fallback`: Groq was configured but the deterministic extractor handled a provider, network, or schema failure.
  - `Demo`: no Groq key was used; the deterministic path handled extraction.

- If the database already contains unrelated demo complaints, use a clean demo database before recording so the duplicate result is easy to explain.

## Video 1 — Working feature demonstration

### 0:00–0:40 — Frame the product

Show the empty workspace.

Say:

> This is an AI-assisted pharmaceutical customer-complaint intake workflow. The controlled form on the left is read-only. I can populate or correct it only through the AIVOA Copilot or a source-document upload. Risk, completeness, duplicate, root-cause, and CAPA decision support appear beneath that controlled form; the right side remains the source conversation.

Point out:

- “AI-managed record” and “Controlled”
- Empty fields showing “Waiting for copilot”
- `Commit to QMS Ledger`, which saves a review-required prototype draft rather than approving it
- The runtime model badge

### 0:40–1:55 — Log an FDF complaint from natural language

Paste this exact prompt:

```text
Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules 500 mg. Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028. Please log this complaint.
```

Pause while the trace runs, then show:

- Complaint source: Pharmacy
- Customer: Apollo Pharmacy
- Product type: FDF
- Product: Amoxicillin Capsules
- Strength: 500 mg
- Batch: AMX240602
- Manufacturing and expiry dates
- Provisional severity: Major
- Recommended QA action, rationale, immediate controls, completeness, and no duplicate yet
- Updated-field indicators and the completed workflow trace
- Missing quantity, exposure, and evidence are flagged rather than invented

Say:

> The extractor structures only the supplied facts. Risk and investigation guidance are generated separately, so the language model is not allowed to make a final recall, release, root-cause, or regulatory decision.

Add:

> The reference video visually fills some values that are not stated in its prompt. This version intentionally keeps those regulated facts missing and uses the completeness checker to request them.

### 1:55–2:50 — Edit without losing the existing record

Paste this exact correction:

```text
Sorry, the batch number is BMX24602 and the affected quantity is 48 capsules.
```

Show that:

- Batch becomes BMX24602.
- Affected quantity becomes 48 capsules.
- Product, customer, dates, description, and evidence remain unchanged.
- The assistant reports the changed fields.
- Risk is recalculated.
- The assistant asks that dates be reconciled against batch master data because the batch changed.

Say:

> The backend applies an all-optional patch. Missing values in a correction preserve the current record instead of blanking it.

### 2:50–3:30 — Deliberately save the QA draft

Click `Commit to QMS Ledger`.

Show:

- The `Saved` notice.
- The generated complaint number, such as `CMP-2026-00001`.
- The record still says that QA review is required.

Say:

> Save creates or versions a draft complaint record. It does not approve the complaint or accept the AI assessment.

### 3:30–4:35 — Demonstrate duplicate detection

Click `Start over`. Explain that this clears the frontend workspace but does not delete the saved complaint.

Paste:

```text
Apollo Pharmacy reported discolored Amoxicillin Capsules 500 mg from batch BMX24602. Affected quantity is 8 capsules and the sample is available.
```

Show the duplicate card linking back to the saved `CMP-...` number. Point out the percentage and reasons such as same batch, product, and complaint category.

Say:

> The system compares against deliberately saved complaints, not unfinished sessions. It surfaces a possible duplicate for QA review but never auto-links or closes either record.

Do not save this suspected duplicate during the demonstration.

### 4:35–6:05 — Upload and extract a realistic API complaint PDF

Click `Start over`, select the attachment button, and upload:

```text
output/pdf/metformin-api-customer-complaint.pdf
```

Show the attachment in the conversation and the document trace. Then show the core extracted facts:

- Northstar Formulations Private Limited
- Metformin Hydrochloride
- Product type API
- IP/BP grade
- Batch MFH260712A
- Manufacturing and retest dates
- 25 kg affected
- Foreign particulate matter
- Source channel “Document upload” and the source filename
- Complaint source “Customer email”
- Originating site/block and impacted NPM from explicit PDF fields
- Provisional Critical risk for visible foreign matter in an API primary container, with laboratory particle identification and manufacturing/batch-record review
- The explicit QA-review disclaimer: this is not a recall, release, or batch-disposition decision

Say:

> The parser extracts embedded PDF text, keeps the original file bytes, extracted text, filename, size, and SHA-256, and then sends the text through the same LangGraph workflow. This prototype does not perform OCR on scanned images.

### 6:05–6:55 — Correct the uploaded complaint conversationally

Paste:

```text
Correction: the batch is CHG260712A and affected quantity is 50 kg across 2 HDP drums. No adverse event was reported.
```

Show:

- Batch CHG260712A
- 50 kg affected
- Two containers / HDPE drum details
- No adverse event reported
- Product, API grade, dates, and source filename preserved

Say:

> A document-created record remains conversational. The correction changes explicit fields and reruns the risk, completeness, duplicate, and recommendation nodes.

### 6:55–7:50 — Close with model and fallback disclosure

Point to the model badge and say the line matching the current run:

For `Groq`:

> This run used Groq for structured fact extraction. Exact identifiers confirmed by deterministic parsing take precedence, while risk, completeness, duplicate, root-cause, and CAPA support remain inspectable Python logic.

For `Demo`:

> This run is intentionally in deterministic demo mode because no Groq key is present. The same end-to-end workflow remains available, and the UI reports the mode rather than pretending an LLM was called.

For `Groq fallback`:

> Groq was configured, but this request fell back after a provider, network, or schema failure. The response and workflow trace disclose that fallback rather than hiding it.

Finish with:

> The assignment names `gemma2-9b-it`, which Groq retired on 8 October 2025. The current code still uses Groq and defaults to `llama-3.3-70b-versatile`, the context alternative explicitly allowed by the assignment. No OpenAI API key is used. Every AI output remains a draft for authorised human review.

## Video 2 — End-to-end code walkthrough

### 0:00–0:35 — State the path you will trace

Say:

> I will trace one request from the React composer and Redux state, through the FastAPI endpoint and LangGraph workflow, into SQL persistence, and then back into the read-only complaint form and AI Copilot Risk Assessment.

Use this call chain as the roadmap:

```text
ChatComposer
  -> App event handler
  -> Redux async thunk
  -> frontend API adapter
  -> FastAPI route
  -> ComplaintService
  -> LangGraph
  -> repository / database
  -> CopilotResponse
  -> Redux applyResponse
  -> ComplaintForm
       -> ComplaintSections
       -> RiskAssessmentPanel
       -> Commit to QMS Ledger
```

### 0:35–2:05 — React input and Redux

Open `frontend/src/components/ChatComposer.tsx`.

Show:

- Text submit and Enter handling
- Attachment selection and drag/drop
- Client validation for PDF, EML, or TXT and 10 MB
- The two example complaint prompts

Open `frontend/src/App.tsx`.

Show:

- `handleSend`: adds the visible user message and dispatches `submitPrompt`
- `handleUpload`: adds the attachment message and dispatches `submitDocument`
- `handleSave`: dispatches `persistComplaint`
- Redux state flowing into `ComplaintForm`, `ComplaintSections`, and `CopilotPanel`

Open `frontend/src/features/complaint/complaintSlice.ts`.

Show:

- `submitPrompt`, `submitDocument`, and `persistComplaint`
- Pending, fulfilled, and rejected states
- `applyResponse` storing `sessionId`, complaint, risk, completeness, duplicates, trace, changed fields, mode, and assistant reply

Say:

> Redux is the single frontend workspace state. The session ID returned on the first request is included on later edits so the backend can patch the same controlled record.

### 2:05–3:05 — Frontend API contract

Open `frontend/src/features/complaint/api.ts`.

Show the three write calls:

- `POST /api/copilot/chat`
- `POST /api/copilot/upload`
- `POST /api/complaints/{session_id}/save`

Point out:

- `VITE_API_URL`, defaulting to `http://localhost:8000/api`
- JSON for chat and `FormData` for upload
- `normalizeComplaint`, `normalizeAssessment`, `normalizeCompleteness`, `normalizeDuplicates`, and `normalizeTrace`
- Backend-to-UI aliases such as `product_strength -> strength` and `complaint_category -> defect_category`

Say:

> The API adapter isolates backend schema names from presentation names. Components receive one stable frontend shape.

### 3:05–4:10 — FastAPI routes and orchestration

Open `backend/app/main.py`.

Show:

- Pydantic response models on each route
- `/api/copilot/chat`
- `/api/copilot/upload`
- `/api/complaints/{session_id}/save`
- Session, message, audit, complaint-list, and health endpoints
- CORS and the 10 MB server-side upload read limit

Open `backend/app/services.py`.

Trace:

- `process_chat` or `process_upload`
- `get_or_create_session`
- Upload parsing and source persistence
- `_run`
- `self.graph.invoke(...)`
- Session update, field-level audit events, workflow audit, and assistant message persistence

Say:

> The service is the transaction boundary. The same graph processes text and extracted documents, and the database session commits or rolls back as one unit.

### 4:10–5:45 — Document parsing and LangGraph

Open `backend/app/document_parser.py`.

Show:

- Safe basename handling
- Extension, empty-file, and size checks
- `pypdf` embedded-text extraction
- MIME email parsing and TXT decoding
- SHA-256 and original-byte retention
- Explicit no-OCR error for image-only PDFs

Open `backend/app/ai/graph.py`.

Walk through the compiled nodes in order:

1. `route_intent`
2. `extract_fields` for log, edit, or document input
3. `risk_triage`
4. `completeness_check`
5. `duplicate_check`
6. `investigation_support`
7. `compose_response`

Point out that a review-only prompt can skip extraction and start at risk triage.

Say:

> LangGraph makes the route and every decision-support stage explicit. Each node appends a human-readable trace entry returned to the frontend and stored in the audit event.

### 5:45–6:50 — Groq extraction and deterministic fallback

Open `backend/app/ai/extraction.py`.

Show:

- `ComplaintPatch`, structured JSON output, temperature zero, timeout, and one retry
- Prompt rules that prohibit invented identifiers, exposure, outcomes, or regulatory decisions
- Deterministic extraction running for every request
- Deterministic values overriding LLM values for exact identifiers
- `demo`, `groq`, and `groq_fallback`

Open `backend/app/config.py`.

Show:

- `GROQ_API_KEY`
- Configurable `GROQ_MODEL`
- Default `llama-3.3-70b-versatile`
- `force_demo_mode`

Say:

> The assignment model `gemma2-9b-it` is retired. I kept Groq as the provider, made the model configurable, and disclose the runtime mode. The fallback is an availability control, not a claim that regex is equivalent to an LLM.

### 6:50–7:50 — Decision support, duplicate logic, and persistence

Open `backend/app/ai/decision_support.py`.

Show:

- `apply_patch`, which preserves fields absent from a correction
- Explainable risk signals and explicit uncertainty
- Weighted completeness and follow-up questions
- Duplicate weights and the 0.55 candidate threshold
- Root-cause hypotheses and CAPA options labelled as recommendations

Open `backend/app/models.py` and `backend/app/repository.py`.

Show:

- `copilot_sessions`
- `chat_messages`
- `audit_events`
- `source_documents`
- `complaints`
- Complaint number generation and version increment on resave
- Duplicate search over saved complaints, excluding the active session

Mention `backend/app/db.py`: PostgreSQL is intended; local SQLite keeps evaluator setup simple when `DATABASE_URL` is not configured.

### 7:50–8:40 — Response back to the UI and evidence

Open `backend/app/schemas.py` and point to `CopilotResponse`.

Then return to:

- `frontend/src/features/complaint/api.ts`
- `frontend/src/features/complaint/complaintSlice.ts`
- `frontend/src/components/ComplaintForm.tsx`
- `frontend/src/components/RiskAssessmentPanel.tsx`
- `frontend/src/components/TraceBar.tsx`

Say:

> The response is validated by Pydantic, normalised at the frontend boundary, applied atomically in Redux, and rendered into the read-only record, provisional risk panel, completeness result, duplicate candidate, conversation changes, and graph trace.

Finish by showing:

- `backend/tests/test_api.py`
- `backend/tests/test_uploads.py`
- `backend/tests/test_extraction.py`

Say:

> The tests cover log, edit, save, versioning, duplicate detection, PDF, EML and TXT extraction, audit history, and provider fallback. This is a reviewable prototype, not a validated production QMS or autonomous quality decision-maker.
