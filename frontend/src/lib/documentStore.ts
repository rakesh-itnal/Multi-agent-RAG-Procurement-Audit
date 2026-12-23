/**
 * documentStore.ts — the vector database of public mode, inside the visitor's browser.
 *
 * Text chunks and their vectors are saved in IndexedDB, so they survive a reload, belong to this
 * browser only, and never sit on a server next to somebody else's documents.
 */

// The app's old name, on purpose: a new one would orphan documents visitors already saved
const DB_NAME = "meridian-documents";
const STORE = "documents";
// Raise this when the embedding model changes: old and new vectors cannot be compared.
const DB_VERSION = 1;

export interface Chunk {
  text: string;
  page: number;
}

export interface StoredDocument {
  name: string;
  pages: number;
  chunks: Chunk[];
  vectors: Float32Array[];
  addedAt: number;
}

export interface Passage {
  text: string;
  source: string;
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open(DB_NAME, DB_VERSION);
    open.onupgradeneeded = () => {
      if (open.result.objectStoreNames.contains(STORE)) open.result.deleteObjectStore(STORE);
      open.result.createObjectStore(STORE, { keyPath: "name" });
    };
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => reject(new Error("This browser blocks local storage, so documents cannot be saved."));
  });
}

async function run<T>(mode: IDBTransactionMode, action: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openDb();
  try {
    return await new Promise<T>((resolve, reject) => {
      const tx = db.transaction(STORE, mode);
      const req = action(tx.objectStore(STORE));
      tx.oncomplete = () => resolve(req.result);
      tx.onerror = tx.onabort = () => reject(tx.error ?? new Error("Could not use the browser's document storage."));
    });
  } finally {
    db.close();
  }
}

export const listDocuments = () => run<StoredDocument[]>("readonly", (s) => s.getAll());
export const deleteDocument = (name: string) => run("readwrite", (s) => s.delete(name));
export const deleteAllDocuments = () => run("readwrite", (s) => s.clear());

/** Same name = same document: indexing a file again replaces it. */
export const saveDocument = (doc: StoredDocument) => run("readwrite", (s) => s.put(doc));

/** Scale to length 1, so a plain dot product equals cosine similarity. */
export function normalise(vector: number[]): Float32Array {
  const length = Math.hypot(...vector) || 1;
  return Float32Array.from(vector, (x) => x / length);
}

function dot(a: Float32Array, b: Float32Array): number {
  let sum = 0;
  for (let i = 0; i < a.length; i++) sum += a[i] * b[i];
  return sum;
}

/** The closest `perVector` chunks for each search vector, merged without duplicates. */
export function findPassages(docs: StoredDocument[], queries: number[][], perVector: number): Passage[] {
  const found = new Map<string, Passage>();
  for (const query of queries.map(normalise)) {
    docs
      .flatMap((doc) => doc.chunks.map((chunk, i) => ({ doc, chunk, score: dot(query, doc.vectors[i]) })))
      .sort((a, b) => b.score - a.score)
      .slice(0, perVector)
      .forEach(({ doc, chunk }) => {
        if (!found.has(chunk.text)) {
          found.set(chunk.text, { text: chunk.text, source: `${doc.name.slice(0, 250)}, page ${chunk.page}` });
        }
      });
  }
  return [...found.values()];
}
