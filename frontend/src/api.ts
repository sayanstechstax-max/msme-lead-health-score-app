// api.ts — thin client for the FastAPI backend
import type { AppRow, DocsResponse, HealthCard } from "./types";

// Base URL resolution:
//  - VITE_API_URL set to a full URL  -> use it (separate backend host)
//  - VITE_API_URL explicitly ""       -> same-origin (backend serves this app)
//  - VITE_API_URL undefined           -> local dev default
const _env = import.meta.env.VITE_API_URL;
const BASE = _env === undefined ? "http://localhost:8000" : _env;

export async function getApplications(): Promise<AppRow[]> {
  const r = await fetch(`${BASE}/api/applications`);
  if (!r.ok) throw new Error("Failed to load applications");
  return r.json();
}

export async function getDocuments(id: string): Promise<DocsResponse> {
  const r = await fetch(`${BASE}/api/documents/${id}`);
  if (!r.ok) throw new Error("Failed to load documents");
  return r.json();
}

export async function scoreById(id: string): Promise<HealthCard> {
  const r = await fetch(`${BASE}/api/score/${id}`);
  if (!r.ok) throw new Error("Failed to score application");
  return r.json();
}

export async function scoreUploaded(file: File): Promise<HealthCard> {
  const fd = new FormData();
  fd.append("file", file);
  const r = await fetch(`${BASE}/api/score`, { method: "POST", body: fd });
  if (!r.ok) throw new Error("Failed to score document");
  return r.json();
}

export async function getRawData(id: string): Promise<any> {
  const r = await fetch(`${BASE}/api/raw/${id}`);
  if (!r.ok) throw new Error("Failed to load raw data");
  return r.json();
}
