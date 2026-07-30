# AIVOA complaint workspace

React, TypeScript, Redux Toolkit, and Vite frontend for AI-controlled pharmaceutical complaint intake.

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

The app runs at `http://localhost:5173` and expects the FastAPI service at
`http://localhost:8000/api`. Complaint fields are intentionally read-only:
messages and document uploads are the only paths that update the record.

Useful commands:

```powershell
npm run build
npm run lint
```

The Redux workflow lives in `src/features/complaint`; API payloads are normalized
in `api.ts`, while the form and copilot are composed from focused components under
`src/components`.
