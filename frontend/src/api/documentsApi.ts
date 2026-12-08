import { apiFetch } from "./client";
import type { DocumentRead } from "../types/api";

export function listDocuments(): Promise<DocumentRead[]> {
  return apiFetch<DocumentRead[]>("/documents");
}

export function uploadDocument(
  file: File,
  sessionId?: string,
): Promise<DocumentRead> {
  const formData = new FormData();
  formData.append("file", file);
  if (sessionId) {
    formData.append("session_id", sessionId);
  }
  return apiFetch<DocumentRead>("/documents", {
    method: "POST",
    body: formData,
  });
}

export function deleteDocument(documentId: string): Promise<void> {
  return apiFetch<void>(`/documents/${documentId}`, { method: "DELETE" });
}
