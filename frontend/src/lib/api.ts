/**
 * api.ts — Centralized API client for the FastAPI backend.
 *
 * In public mode (APP_MODE=public) each request carries the visitor's own Gemini key, and documents
 * live in the browser (documentStore.ts) instead of on the server.
 */
import { findPassages, listDocuments, normalise, saveDocument, type Chunk } from "@/lib/documentStore";
import { getGeminiKey } from "@/lib/geminiKey";

const BASE_URL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://localhost:8081" : "");

class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

const PLAIN_ERRORS: Record<number, string> = {
  413: "This file is too large.",
  504: "This took too long and was stopped. Please try again.",
};

async function request<T = unknown>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, options);
  if (!res.ok) {
    const { detail } = await res.json().catch(() => ({ detail: null }));
    const message = typeof detail === "string" ? detail : PLAIN_ERRORS[res.status] ?? `HTTP ${res.status}`;
    throw new ApiError(message, res.status);
  }
  return res.json();
}

const jsonBody = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

// ─── Public mode ─────────────────────────────────────────────

const EMBED_BATCH = 50;
const MAX_PDF_BYTES = 4 * 1024 * 1024; // the host refuses larger requests

/** A request with the visitor's key. The key goes in a header: URLs end up in logs and history. */
function requestWithKey<T>(path: string, options: RequestInit, key = getGeminiKey()): Promise<T> {
  if (!key) throw new ApiError("Add your own Gemini API key first (the key button in the sidebar).", 401);
  return request<T>(path, { ...options, headers: { ...options.headers, "X-Gemini-Api-Key": key } });
}

export async function checkGeminiKey(key: string) {
  return requestWithKey("/api/public/check-key", { method: "POST" }, key);
}

/** Free keys allow only so many embeddings per minute, so wait and continue instead of failing. */
async function embedBatch(texts: string[]): Promise<number[][]> {
  for (let attempt = 1; ; attempt++) {
    try {
      return (await requestWithKey<{ vectors: number[][] }>("/api/public/embed", jsonBody({ texts }))).vectors;
    } catch (err) {
      if (!(err instanceof ApiError) || err.status !== 429 || attempt === 4) throw err;
      await new Promise((resolve) => setTimeout(resolve, 20_000));
    }
  }
}

async function indexInBrowser(file: File): Promise<UploadResponse> {
  if (file.size > MAX_PDF_BYTES) throw new ApiError("This PDF is larger than 4 MB.", 413);
  const form = new FormData();
  form.append("file", file);
  const { pages, chunks } = await requestWithKey<{ pages: number; chunks: Chunk[] }>(
    "/api/public/extract", { method: "POST", body: form },
  );
  if (chunks.length === 0) {
    return { results: [{ filename: file.name, status: "skipped", reason: "No text found (this may be a scanned PDF)." }] };
  }

  const vectors: Float32Array[] = [];
  for (let i = 0; i < chunks.length; i += EMBED_BATCH) {
    const batch = await embedBatch(chunks.slice(i, i + EMBED_BATCH).map((c) => c.text));
    vectors.push(...batch.map(normalise));
  }
  await saveDocument({ name: file.name, pages, chunks, vectors, addedAt: Date.now() });
  return { results: [{ filename: file.name, status: "ingested", pages, chunks: chunks.length }] };
}

async function askInBrowser(query: string, retrieverType: string) {
  const docs = await listDocuments();
  if (docs.length === 0) throw new Error("Add a document first, under Index Documents.");
  const search = await requestWithKey<{ vectors: number[][]; chunks_per_vector: number }>(
    "/api/public/search-vectors", jsonBody({ query, retriever_type: retrieverType }),
  );
  const passages = findPassages(docs, search.vectors, search.chunks_per_vector);
  return requestWithKey<{ answer: string }>(
    "/api/public/answer", jsonBody({ query, retriever_type: retrieverType, passages }),
  );
}

// ─── RAG ─────────────────────────────────────────────────────

interface UploadResponse {
  results: Array<{ filename: string; status: string; reason?: string; pages?: number; chunks?: number }>;
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  if ((await getAppMode()) === "public") return indexInBrowser(file);
  const form = new FormData();
  form.append("files", file);
  return request<UploadResponse>("/api/rag/upload", { method: "POST", body: form });
}

export async function listUploads() {
  return request("/api/rag/uploads");
}

export async function askQuestion(query: string, retrieverType: string = "similarity") {
  if ((await getAppMode()) === "public") return askInBrowser(query, retrieverType);
  return request<{ answer: string }>("/api/rag/ask", jsonBody({ query, retriever_type: retrieverType }));
}

/** Index every PDF in the document store: local folder (APP_MODE=local) or GCS bucket (APP_MODE=cloud). */
export async function triggerStoreIngestion() {
  return request<{ status: string; files: number; pages: number; chunks: number }>("/api/rag/ingest", { method: "POST" });
}

// ─── Agent ───────────────────────────────────────────────────

export async function runAudit(requestText: string) {
  const send = (await getAppMode()) === "public" ? requestWithKey : request;
  return send<{
    risk_result: string;
    tax_result: string;
    control_result: string;
    cfo_memo: string;
  }>("/api/agent/audit", jsonBody({ request_text: requestText }));
}

// ─── Health ──────────────────────────────────────────────────

export async function healthCheck() {
  return request("/api/health");
}

export type AppMode = "local" | "cloud" | "public";

export interface SystemStatus {
  mode?: AppMode;
  backend?: { status: string; uptime?: string; python_version?: string; platform?: string };
  gcp?: { project_id: string; region: string };
  storage?: { location: string; gcs_bucket: string; gcs_prefix: string };
  vector_search?: { backend: string; index_id: string; endpoint_id: string; stream_update: boolean };
  models?: { embedding: string; llm: string; llm_framework: string };
  ingestion?: { uploads_this_session: number };
}

export async function getSystemStatus() {
  return request<SystemStatus>("/api/status");
}

let appMode: Promise<AppMode> | undefined;

/** Asked once and remembered; asked again if the backend could not be reached. */
export function getAppMode(): Promise<AppMode> {
  appMode ??= getSystemStatus()
    .then((status) => status.mode ?? "local")
    .catch((err) => {
      appMode = undefined;
      throw err;
    });
  return appMode;
}
