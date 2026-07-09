# MSME Lead & Health Score — React + TypeScript app

This is the full product app: **login → dashboard → documents → extraction → health card**,
built as a React + TypeScript frontend talking to a Python (FastAPI) backend that runs
the real scoring engine.

## What's what

- `backend/api.py` — FastAPI server. Wraps the existing Python scoring engine (unchanged)
  and exposes it over HTTP.
- `frontend/` — React + TypeScript single-page app (Vite). The whole user journey.

## Prerequisites (install once)

1. **Python 3.11+** — https://www.python.org/downloads/ (tick "Add Python to PATH").
2. **Node.js 18+** — https://nodejs.org/ (the "LTS" version).

## How to run (two terminals)

You need the backend and frontend running at the same time, in two separate terminals.

### Terminal 1 — start the backend (the scoring engine)

```
cd msme-lead-health-score-app-ver2
pip install pyyaml openpyxl scikit-learn fastapi "uvicorn[standard]"
cd backend
uvicorn api:app --port 8000
```

Leave this running. It prints `Uvicorn running on http://127.0.0.1:8000`.

### Terminal 2 — start the frontend (the app you see)

```
cd msme-lead-health-score-app-ver2/frontend
npm install
npm run dev
```

It prints a local URL, usually `http://localhost:5173`. **Open that in your browser.**

That's it — you'll land on the login screen. Click "Sign in" and walk the whole journey.

## The flow

1. **Login** → Sign in
2. **Dashboard** → the 5 applications, scored live by the Python engine
3. Click a business → **Documents** (what raw data exists)
4. **Extract & Analyse** → animation → the engine scores it
5. **Health Card** → the full result (radar, cash-flow, benchmark, network graph, appraisal, model panel)
6. **New Application** → download a sample doc, upload it, watch it score live

## Notes

- The backend must be running for the frontend to show data. If the dashboard says
  "cannot reach the scoring API," start the backend (Terminal 1).
- Scores come from the real engine — try uploading `sample_application_Apex.json` under
  "New Application" to watch the fraud gates fire live.
- Data is synthetic; the ML is trained on proxy labels (methodology demo, not real
  predictive power) — same honest framing as the rest of the project.
