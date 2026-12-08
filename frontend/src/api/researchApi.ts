import { API_BASE_URL, ApiError } from "./client";
import type {
  AgentStepPayload,
  CompletedPayload,
  ErrorPayload,
  SessionStartedPayload,
} from "../types/api";

export interface StreamHandlers {
  onSessionStarted?: (payload: SessionStartedPayload) => void;
  onAgentStep?: (payload: AgentStepPayload) => void;
  onCompleted?: (payload: CompletedPayload) => void;
  onError?: (payload: ErrorPayload) => void;
}

function dispatchSseBlock(block: string, handlers: StreamHandlers): void {
  let eventName = "";
  const dataLines: string[] = [];

  for (const rawLine of block.split(/\r?\n/)) {
    if (rawLine.startsWith("event:")) {
      eventName = rawLine.slice(6).trim();
    } else if (rawLine.startsWith("data:")) {
      dataLines.push(rawLine.slice(5).trim());
    }
  }

  if (!eventName || dataLines.length === 0) {
    return;
  }

  const parsed = JSON.parse(dataLines.join("\n"));
  if (eventName === "session_started") {
    handlers.onSessionStarted?.(parsed as SessionStartedPayload);
  } else if (eventName === "agent_step") {
    handlers.onAgentStep?.(parsed as AgentStepPayload);
  } else if (eventName === "completed") {
    handlers.onCompleted?.(parsed as CompletedPayload);
  } else if (eventName === "error") {
    handlers.onError?.(parsed as ErrorPayload);
  }
}

export async function streamResearchRequest(
  query: string,
  maxIterations: number,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/research/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, max_iterations: maxIterations }),
    signal,
  });

  if (!response.ok) {
    let detail = `Stream request failed (${response.status})`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // Non-JSON response
    }
    throw new ApiError(detail, response.status);
  }

  if (!response.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split(/\r?\n\r?\n/);
    // Keep any incomplete trailing frame in buffer until the next chunk arrives
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (block.trim()) {
        dispatchSseBlock(block, handlers);
      }
    }
  }

  if (buffer.trim()) {
    dispatchSseBlock(buffer, handlers);
  }
}
