# AIVOA AI-Powered Customer Complaint Management

An interview-ready pharmaceutical complaint workflow built with the assignment's mandatory stack: React + Redux, FastAPI, LangGraph, Groq, PostgreSQL, and Google Inter.

The key product rule is enforced in the interface: **the complaint form cannot be filled manually**. A user describes a complaint or uploads a source document in the copilot; the agent extracts facts, preserves prior values during corrections, updates the controlled record, and produces an explainable provisional risk assessment for QA review.

![AIVOA complaint workspace](docs/assets/aivoa-complaint-workspace.png)

## What is implemented

- Conversational complaint logging from realistic API and FDF narratives.
- Natural-language edits that update only corrected fields and preserve the rest.
- PDF, EML, and TXT extraction with source hashing and retained extracted text.
- AI Copilot Risk Assessment: provisional Critical / Major / Minor severity, rationale, patient or process impact, likelihood, detectability, exposure status, immediate controls, and next QA action.
- AI Complaint Summary that is regenerated after every prompt, document, and correction.
- Complaint Completeness Checker with targeted follow-up questions.
- Duplicate Complaint Detection against saved complaints.
- Root-cause investigation hypotheses and CAPA options.
- Redux-managed form, conversation, loading, error, trace, and save state.
- LangGraph workflow trace shown in the UI.
- PostgreSQL persistence for complaint sessions, source documents, messages, saved versions, and field-level audit events.
- Deterministic offline mode and automatic Groq failure fallback so the complete workflow remains demonstrable without a key.
- Responsive record/copilot tabs on mobile, keyboard-accessible controls, visible focus, status text that does not rely on color, and reduced-motion support.

![AI risk assessment and bonus tools](docs/assets/aivoa-risk-and-bonus-tools.png)

Every risk, root-cause, CAPA, recall, Pharmacovigilance, and Regulatory Affairs output is labelled as an AI recommendation requiring authorised review.

## Architecture

```mermaid
flowchart LR
    U["Prompt or PDF / EML / TXT"] --> R["React UI"]
    R --> X["Redux Toolkit state"]
    X --> A["FastAPI endpoints"]
    A --> S["Complaint service"]
    S --> G["LangGraph StateGraph"]
    G --> I["Route intent"]
    I --> E["Extract and merge facts"]
    E --> T["Risk triage"]
    T --> C["Completeness"]
    C --> D["Duplicate check"]
    D --> P["Root-cause and CAPA support"]
    P --> O["Compose audited response"]
    S <--> DB[("PostgreSQL")]
    O --> X
    X --> F["Read-only complaint form + copilot"]
```

The LLM is deliberately bounded. Groq performs structured fact extraction; exact deterministic identifiers take precedence, and the risk/completeness/recommendation logic remains inspectable. LangGraph owns orchestration and emits the trace that the frontend renders. See [graph.py](backend/app/ai/graph.py), [extraction.py](backend/app/ai/extraction.py), and [decision_support.py](backend/app/ai/decision_support.py).

## Repository layout

```text
backend/
  app/
    ai/                 LangGraph, extraction, risk and recommendation logic
    main.py             FastAPI routes
    models.py           SQLAlchemy persistence model
    repository.py       Database access and audit history
    services.py         End-to-end use cases
  tests/                API, edit, audit, duplicate and document tests
  docker-compose.yml    PostgreSQL 17 for the assignment runtime
frontend/
  src/
    app/                Typed Redux store and hooks
    features/complaint/ Async thunks, slice and API normalization
    components/         Complaint form/sections, risk panel, chat and composer
output/pdf/             Polished sample API complaint PDF
samples/                Realistic EML complaint
scripts/                Reproducible sample-document generator
docs/                   Demo and interview walkthroughs
```

## Run locally

Prerequisites: Node.js 20+, Python 3.11+, and optionally Docker Desktop for PostgreSQL. `uv` is recommended for the Python environment.

### 1. Backend

```powershell
cd backend
uv venv --python 3.11
uv pip install --python .venv -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

With no `.env`, the backend uses a local SQLite demo database and deterministic extraction. This is a zero-infrastructure evaluator fallback; PostgreSQL is the assignment database and is configured below.

### 2. Frontend

In a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). FastAPI docs are at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. PostgreSQL + Groq assignment mode

```powershell
cd backend
docker compose up -d postgres
Copy-Item .env.example .env
```

Add a newly created Groq token to `backend/.env`:

```dotenv
GROQ_API_KEY=your_token_here
DATABASE_URL=postgresql+psycopg://aivoa:aivoa@localhost:5432/aivoa
GROQ_MODEL=llama-3.3-70b-versatile
```

Restart FastAPI. `GET /api/health` reports the database, model, and whether the service is in `groq` or `demo` mode.

### Why the repository does not default to `gemma2-9b-it`

The assignment names `gemma2-9b-it`, but Groq retired that model on 8 October 2025. The project stays on Groq and defaults to the assignment's explicitly permitted context alternative, `llama-3.3-70b-versatile`; `GROQ_MODEL` remains configurable without code changes in case Groq deprecates it later. This avoids submitting a workflow that fails with a valid new token while staying literal to the requested stack. See Groq's [official deprecation history](https://console.groq.com/docs/deprecations) and [supported models](https://console.groq.com/docs/models).

## Deploy to Render

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/YashVarpe05/AIVOA)

The root `Dockerfile` builds React and serves the resulting assets from the same FastAPI process, so the deployed UI and `/api` share one HTTPS origin. `render.yaml` creates a free web service and a free PostgreSQL 18 database in Singapore. During the initial Blueprint setup, Render prompts for `GROQ_API_KEY`; the value is stored as a Render secret and is never committed.

After deployment, verify `/api/health` reports `database: postgresql`, `ai_mode: groq`, and `model: llama-3.3-70b-versatile`. Render's free web service can take about a minute to wake after 15 minutes of inactivity, and its free PostgreSQL database expires after 30 days, so this tier is intended for assignment review rather than validated production use.

## Demo workflow

Use the built-in **Try an FDF complaint** action or send the reference-video prompt:

> Apollo Pharmacy reported discolored capsules in Amoxicillin Capsules 500 mg. Batch number AMX240602. Manufacturing date March 2026. Expiry date February 2028. Please log this complaint.

Then correct it:

> Sorry, the batch number is BMX24602 and the affected quantity is 48 capsules.

The product, customer, description, and risk context remain intact while the two corrected fields and dependent risk assessment update.

The reference video fills a few facts that are not present in that prompt. This implementation deliberately leaves unstated quantity, site, and packaging-impact values missing and asks follow-up questions instead of inventing regulated record data.

For document extraction, upload [metformin-api-customer-complaint.pdf](output/pdf/metformin-api-customer-complaint.pdf), then send:

> Correction: the batch is CHG260712A and the affected quantity is 50 kg across two HDPE drums.

The PDF is reproducible after installing `backend/requirements-dev.txt`:

```powershell
.\backend\.venv\Scripts\python.exe scripts\generate_sample_complaint_pdf.py
```

An email alternative is available at [cedarwell-amoxicillin-complaint.eml](samples/cedarwell-amoxicillin-complaint.eml). Save a complaint, start a new session with the same product/batch/defect, and the duplicate checker will surface the earlier record.

The full recording runbook is in [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## API

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Runtime and model status |
| `POST` | `/api/copilot/chat` | Log, edit, or review a complaint |
| `POST` | `/api/copilot/upload` | Extract a PDF, EML, or TXT source |
| `GET` | `/api/sessions/{session_id}` | Restore current controlled state |
| `GET` | `/api/sessions/{session_id}/messages` | Conversation history |
| `GET` | `/api/sessions/{session_id}/audit` | Field-level audit history |
| `POST` | `/api/complaints/{session_id}/save` | Save or version the draft |
| `GET` | `/api/complaints` | List saved complaints |

Chat and upload both return the same envelope: complaint, assessment, completeness, duplicates, changes, assistant message, graph trace, and execution mode.

## Verification

Backend:

```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check app tests
.\.venv\Scripts\python -m pip check
```

Frontend:

```powershell
cd frontend
npm run lint
npm run build
```

Current verification: 17 backend tests pass, Ruff passes, dependencies are consistent, the frontend production build passes, Oxlint passes, and the production dependency audit reports zero vulnerabilities. The actual shipped PDF and its post-upload correction are covered by the backend suite. The complete prompt -> edit -> save workflow and PDF upload were exercised in Chromium at 1440 x 1000 and 390 x 844; both empty and populated states pass an axe accessibility scan. A separate PostgreSQL 18 smoke run verified schema creation, complaint intake, save, and list operations against the PostgreSQL dialect.

## QMS research decisions

The record includes the complaint fields and investigation trail expected by [21 CFR 211.198](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-C/part-211/subpart-J/section-211.198) and [ICH Q7 section 15](https://database.ich.org/sites/default/files/Q7_Guideline.pdf). Risk output follows the science- and patient-protection-oriented principles of [ICH Q9(R1)](https://database.ich.org/sites/default/files/ICH_Q9%28R1%29_Guideline_Step4_2025_0115.pdf), while investigation/CAPA suggestions reflect [ICH Q10](https://database.ich.org/sites/default/files/Q10_Guideline.pdf) and [EU GMP Chapter 8](https://health.ec.europa.eu/document/download/b1eb2292-cb0d-4e3f-aea9-e3fe79faf6e3_en).

Missing fields do not block intake: regulations use "where known," so the product flags gaps and asks follow-ups. Internal Critical / Major / Minor severity is explicitly not presented as FDA Recall Class I / II / III.

## Honest scope

This is a technical-challenge prototype, not a validated production QMS. It does not claim 21 CFR Part 11 compliance, GMP validation, autonomous recall authority, final root-cause determination, CAPA effectiveness, or regulatory reportability decisions. Production hardening would add authentication and RBAC, validated electronic signatures, object storage and malware scanning, master-data reconciliation, migrations, observability, encryption/key management, jurisdiction-specific SOP configuration, and formal computer-system validation.
