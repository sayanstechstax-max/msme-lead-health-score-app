# Deployment Guide — MSME Lead & Health Score

This app is **one web app in two parts**: a **React/TypeScript frontend** and a
**Python FastAPI backend** that runs the scoring engine. This folder is configured
so both can be deployed together as a **single service** (the backend serves the
built frontend), so there is **one public URL and no CORS to configure**.

There are three ways to deploy, easiest first.

---

## Option A — Render.com (easiest, recommended)

Render reads the included `render.yaml` and deploys everything from Docker.

1. Push this project to a GitHub repository.
2. Go to https://render.com → **New +** → **Blueprint**.
3. Point it at your GitHub repo. Render detects `render.yaml`.
4. Click **Apply**. Render builds the Docker image and deploys it.
5. After ~5–10 min you get a public URL like `https://msme-lead-health-score.onrender.com`.

That URL is the whole app — share it with anyone.
*Note:* the free tier sleeps after inactivity; the first visit may take ~30–60s to wake.

---

## Option B — Docker (any host: a VPS, AWS, GCP, Azure, etc.)

The included `Dockerfile` builds the frontend and serves it from the backend in
one container.

```bash
# from the project root
docker build -t msme-health-score .
docker run -p 8000:8000 msme-health-score
```

Open `http://localhost:8000` (or the server's public IP/domain). On a cloud host,
map the container's port to the platform's `$PORT`. That's it — one container, one port.

---

## Option C — Manual (two processes, no Docker)

For a host without Docker. You run the backend and serve the frontend build.

**Backend** (needs Python 3.11+):
```bash
cd backend
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8000
```

**Frontend** (needs Node 18+):
```bash
cd frontend
npm install
# If the backend is on a DIFFERENT host/port, set its public URL first:
#   echo "VITE_API_URL=https://your-backend-url" > .env
npm run build          # produces frontend/dist
```

Then either:
- copy `frontend/dist` into `frontend/dist` next to the backend (the backend
  auto-serves it — this is what the Docker image does), **or**
- serve `frontend/dist` with any static file server / CDN and set
  `VITE_API_URL` to the backend's public URL before building.

---

## Configuration reference

| Setting | Where | Purpose | Default |
|---|---|---|---|
| `PORT` | backend env | Port the server binds to | `8000` |
| `VITE_API_URL` | frontend build-time env | Backend URL the frontend calls. Leave **empty** for same-origin (Docker/Render). Set to a full URL only if frontend and backend are hosted separately. | same-origin |
| `ALLOWED_ORIGINS` | backend env | Comma-separated allowed CORS origins. Only needed if frontend/backend are on different domains. | `*` |

## Health check

`GET /api/health` returns `{"status":"ok", ...}` — use it to confirm the backend is live.

## Notes

- The model trains on ~600 bundled synthetic borrowers. A trained cache
  (`credit_model_cache.pkl`) is included for fast startup; if absent, the backend
  retrains automatically on first boot (a few extra seconds).
- Data is **synthetic** (modelled on real GST/Bank/UPI/EPFO formats). This is a
  prototype demonstrating methodology, not a production credit system.
- After deploying, **test the public URL from a fresh device** (e.g. your phone)
  to confirm the cold-start experience works before sharing it.
