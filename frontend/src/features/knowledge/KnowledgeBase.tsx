import { ChangeEvent, useState } from "react";
import { FileText, Loader2, Trash2, Upload } from "lucide-react";
import { deleteDocument, uploadDocument } from "../../api/documentsApi";
import type { DocumentRead } from "../../types/api";

interface KnowledgeBaseProps {
  documents: DocumentRead[];
  onRefresh: () => Promise<void>;
}

export function KnowledgeBase({ documents, onRefresh }: KnowledgeBaseProps) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    try {
      await uploadDocument(file);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleDelete = async (documentId: string) => {
    setError(null);
    try {
      await deleteDocument(documentId);
      await onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="workspace-stack">
      <div className="card upload-card">
        <div>
          <h2 className="section-title">Knowledge Base (ChromaDB + PostgreSQL)</h2>
          <p className="muted-desc">
            Upload <code>.pdf</code>, <code>.md</code>, or <code>.txt</code> files.
            They are chunked, embedded with Gemini, stored in ChromaDB, and searched
            automatically by the Researcher node.
          </p>
        </div>

        <label className={`btn btn-primary upload-btn ${uploading ? "disabled" : ""}`}>
          {uploading ? <Loader2 size={16} className="spin" /> : <Upload size={16} />}
          {uploading ? "Indexing into ChromaDB..." : "Upload Document"}
          <input
            type="file"
            accept=".pdf,.md,.markdown,.txt"
            onChange={handleFileUpload}
            disabled={uploading}
            hidden
          />
        </label>
      </div>

      {error && (
        <div className="card error-banner">
          <strong>Error:</strong> {error}
        </div>
      )}

      <div className="card">
        <h3 className="subsection-title">Indexed Documents ({documents.length})</h3>
        {documents.length === 0 ? (
          <p className="empty-muted">
            No documents uploaded yet. Upload a file above to enable RAG retrieval.
          </p>
        ) : (
          <div className="doc-list">
            {documents.map((doc) => (
              <div key={doc.id} className="doc-row">
                <div className="doc-info">
                  <FileText size={18} className="doc-icon" />
                  <div>
                    <div className="doc-name">{doc.filename}</div>
                    <div className="doc-meta">
                      <span className={`status-pill status-${doc.status}`}>
                        {doc.status}
                      </span>
                      <span>{doc.chunk_count} chunks</span>
                      <span>Collection: {doc.chroma_collection}</span>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Delete document"
                  onClick={() => handleDelete(doc.id)}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
