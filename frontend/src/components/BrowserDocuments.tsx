import { useCallback, useEffect, useState } from "react";
import { FileText, Trash2 } from "lucide-react";
import { deleteAllDocuments, deleteDocument, listDocuments, type StoredDocument } from "@/lib/documentStore";

/** Public mode: the documents saved in this browser, with a way to delete them. */
export default function BrowserDocuments() {
  const [docs, setDocs] = useState<StoredDocument[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (change?: () => Promise<unknown>) => {
    try {
      await change?.();
      setDocs(await listDocuments());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read the saved documents.");
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  return (
    <div className="rounded-xl border border-border bg-card shadow-sm p-6">
      <div className="flex items-center justify-between gap-4 mb-4">
        <div>
          <h3 className="text-lg font-bold font-heading text-card-foreground">Saved in this browser</h3>
          <p className="text-sm text-muted-foreground mt-1">Only you can search these. They are not stored on our server.</p>
        </div>
        {!!docs?.length && (
          <button
            onClick={() => refresh(deleteAllDocuments)}
            className="text-sm font-medium text-muted-foreground hover:text-destructive flex items-center gap-1.5 shrink-0"
          >
            <Trash2 className="w-4 h-4" /> Delete all
          </button>
        )}
      </div>
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
      {docs?.length === 0 && <p className="text-sm text-muted-foreground py-8 text-center">No documents yet. Add a PDF first.</p>}
      <ul className="space-y-2">
        {docs?.map((doc) => (
          <li key={doc.name} className="flex items-center gap-3 p-4 rounded-xl border border-border">
            <FileText className="w-5 h-5 text-muted-foreground shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-card-foreground truncate">{doc.name}</p>
              <p className="text-xs text-muted-foreground mt-0.5">{doc.pages} pages, {doc.chunks.length} chunks</p>
            </div>
            <button
              onClick={() => refresh(() => deleteDocument(doc.name))}
              aria-label={`Delete ${doc.name}`}
              className="p-1.5 rounded-lg hover:bg-muted text-muted-foreground hover:text-destructive"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
