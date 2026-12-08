import { useCallback, useRef, useState } from "react";
import { streamResearchRequest } from "../api/researchApi";
import type { AgentStepItem, SessionDetailRead } from "../types/api";

export type StreamStatus = "idle" | "streaming" | "completed" | "error";

export function useResearchStream(onSessionFinished?: () => void) {
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [title, setTitle] = useState<string>("");
  const [query, setQuery] = useState<string>("");
  const [steps, setSteps] = useState<AgentStepItem[]>([]);
  const [finalReport, setFinalReport] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStatus("idle");
    setSessionId(null);
    setTitle("");
    setQuery("");
    setSteps([]);
    setFinalReport("");
    setError(null);
  }, []);

  const abort = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStatus("idle");
  }, []);

  const loadSession = useCallback((detail: SessionDetailRead) => {
    abortRef.current?.abort();
    abortRef.current = null;
    setSessionId(detail.id);
    setTitle(detail.title);
    setQuery(detail.initial_query);
    setFinalReport(detail.final_report ?? "");
    setSteps(
      detail.messages
        .filter((msg) => msg.role === "agent_step" && msg.agent_node)
        .map((msg) => ({
          agent_node: msg.agent_node ?? "unknown",
          content: msg.content,
          metadata: msg.metadata,
        })),
    );
    setError(null);
    setStatus(detail.status === "failed" ? "error" : "completed");
  }, []);

  const startResearch = useCallback(
    async (userQuery: string, maxIterations: number) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setStatus("streaming");
      setSessionId(null);
      setTitle(userQuery.slice(0, 80));
      setQuery(userQuery);
      setSteps([]);
      setFinalReport("");
      setError(null);

      try {
        await streamResearchRequest(
          userQuery,
          maxIterations,
          {
            onSessionStarted: (payload) => {
              setSessionId(payload.session_id);
              setTitle(payload.title);
              onSessionFinished?.();
            },
            onAgentStep: (payload) => {
              setSteps((prev) => [
                ...prev,
                {
                  agent_node: payload.agent_node,
                  content: payload.content,
                  metadata: payload.metadata,
                },
              ]);
            },
            onCompleted: (payload) => {
              setFinalReport(payload.final_report);
              setStatus("completed");
              onSessionFinished?.();
            },
            onError: (payload) => {
              setError(payload.detail);
              setStatus("error");
              onSessionFinished?.();
            },
          },
          controller.signal,
        );
      } catch (err) {
        if ((err as Error).name === "AbortError") {
          return;
        }
        setError(err instanceof Error ? err.message : "Unknown streaming error");
        setStatus("error");
      } finally {
        abortRef.current = null;
      }
    },
    [onSessionFinished],
  );

  return {
    status,
    sessionId,
    title,
    query,
    steps,
    finalReport,
    error,
    startResearch,
    loadSession,
    reset,
    abort,
  };
}
