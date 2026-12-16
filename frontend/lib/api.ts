// Typed client for the DocExtract FastAPI backend.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Field = { value: unknown; confidence: number; evidence: string; issues: string[] };

export type Correction = { field: string; old: unknown; new: unknown; reviewer: string; note: string; at: string };

export type DocRecord = {
  doc_id: string;
  extractor: string;
  fields: Record<string, Field>;
  needs_review: string[];
  status: "needs_review" | "approved";
  confirmed: string[];
  corrections: Correction[];
};

export type DocSummary = { doc_id: string; status: string; open_fields: string[] };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail ?? `Request failed (${res.status})`);
  return body as T;
}

export const listDocuments = () => request<DocSummary[]>("/documents");
export const getText = (id: string) => request<{ text: string }>(`/documents/${id}/text`);
export const extract = (id: string) => request<DocRecord>(`/documents/${id}/extract`, { method: "POST" });
export const review = (
  id: string,
  body: { reviewer: string; corrections: Record<string, unknown>; confirm: string[]; approve: boolean; note: string },
) => request<DocRecord>(`/documents/${id}/review`, { method: "POST", body: JSON.stringify(body) });
export const addDocument = (name: string, text: string) =>
  request<DocRecord>("/documents", { method: "POST", body: JSON.stringify({ name, text }) });
