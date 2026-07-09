# ---- Stage 1: build the React frontend ----
FROM node:20-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
# VITE_API_URL is baked in at build time; override with --build-arg for a
# separate backend host. Empty default = same-origin (works when the backend
# serves the built frontend, as configured below).
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

# ---- Stage 2: python backend that also serves the built frontend ----
FROM python:3.11-slim AS app
WORKDIR /app

# system deps kept minimal
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# copy the whole project (engine, data, caches, backend)
COPY . .

# bring the built frontend in so the backend can serve it as static files
COPY --from=frontend /app/frontend/dist ./frontend/dist

EXPOSE 8000
# PORT is provided by the platform; default 8000 locally
ENV PORT=8000
CMD ["sh", "-c", "cd backend && uvicorn api:app --host 0.0.0.0 --port ${PORT}"]
