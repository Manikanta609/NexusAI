import { apiFetch } from "./client";
import type {
  HealthResponse,
  SessionDetailRead,
  SessionRead,
  SessionStateRead,
} from "../types/api";

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export function listSessions(limit = 30): Promise<SessionRead[]> {
  return apiFetch<SessionRead[]>(`/sessions?limit=${limit}`);
}

export function getSession(sessionId: string): Promise<SessionDetailRead> {
  return apiFetch<SessionDetailRead>(`/sessions/${sessionId}`);
}

export function getSessionState(sessionId: string): Promise<SessionStateRead> {
  return apiFetch<SessionStateRead>(`/sessions/${sessionId}/state`);
}

export function deleteSession(sessionId: string): Promise<void> {
  return apiFetch<void>(`/sessions/${sessionId}`, { method: "DELETE" });
}
