import { FormEvent, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Database,
  FileSearch,
  Loader2,
  Send,
  Square,
} from "lucide-react";
import { getSessionState } from "../../api/sessionsApi";
import type { StreamStatus } from "../../hooks/useResearchStream";
import type { AgentStepItem, SessionStateRead } from "../../types/api";

interface ResearchWorkspaceProps {
  status: StreamStatus;
  sessionId: string | null;
  query: string;
  steps: AgentStepItem[];
  finalReport: string;
  error: string | null;
  onStartResearch: (query: string, maxIterations: number) => void;
  onAbort: () => void;
}

const NODE_LABELS: Record<string, string> = {
  planner: "Planner",
  researcher: "Researcher + RAG",
  reviewer: "Reviewer",
  final_answer: "Final Answer",
  error: "Error",
};

export function ResearchWorkspace({
  status,
  sessionId,
  query,
  steps,
  finalReport,
  error,
  onStartResearch,
  onAbort,
}: ResearchWorkspaceProps) {
  const [inputQuery, setInputQuery] = useState(query);
  const [maxIterations, setMaxIterations] = useState(2);
  const [checkpointState, setCheckpointState] =
    useState<SessionStateRead | null>(null);
  const [showCheckpoint, setShowCheckpoint] = useState(false);
  const [loadingCheckpoint, setLoadingCheckpoint] = useState(false);

  const isStreaming = status === "streaming";

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = inputQuery.trim();
    if (!trimmed || isStreaming) return;
    setCheckpointState(null);
    setShowCheckpoint(false);
    onStartResearch(trimmed, maxIterations);
  };

  const handleToggleCheckpoint = async () => {
    if (!sessionId) return;
    if (showCheckpoint) {
      setShowCheckpoint(false);
      return;
    }
    setLoadingCheckpoint(true);
    try {
      const data = await getSessionState(sessionId);
      setCheckpointState(data);
      setShowCheckpoint(true);
    } catch {
      setCheckpointState(null);
    } finally {
      setLoadingCheckpoint(false);
    }
  };

  return (
    <div className="workspace-stack">
      <form className="card query-card" onSubmit={handleSubmit}>
        <label htmlFor="research-query" className="field-label">
          Ask NEXUS AI to research a topic (streams live LangGraph nodes &amp; ChromaDB sources)
        </label>
        <textarea
          id="research-query"
          className="query-textarea"
          rows={3}
          placeholder="e.g., Compare RAG vs fine-tuning, or ask about documents uploaded to your Knowledge Base..."
          value={inputQuery}
          onChange={(e) => setInputQuery(e.target.value)}
          disabled={isStreaming}
        />
        <div className="query-controls">
          <label className="inline-control">
            <span>Max Review Loops:</span>
            <select
              value={maxIterations}
              onChange={(e) => setMaxIterations(Number(e.target.value))}
              disabled={isStreaming}
            >
              <option value={1}>1 (Single pass)</option>
              <option value={2}>2 (Up to 1 revision)</option>
              <option value={3}>3 (Up to 2 revisions)</option>
            </select>
          </label>

          {isStreaming ? (
            <button
              type="button"
              className="btn btn-danger"
              onClick={onAbort}
            >
              <Square size={16} />
              Stop Stream
            </button>
          ) : (
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!inputQuery.trim()}
            >
              <Send size={16} />
              Run Agent Research
            </button>
          )}
        </div>
      </form>

      {error && (
        <div className="card error-banner">
          <strong>Error:</strong> {error}
        </div>
      )}

      {(steps.length > 0 || isStreaming) && (
        <section className="card">
          <div className="section-header">
            <h2 className="section-title">
              <Bot size={18} />
              LangGraph Execution Trace
            </h2>
            <div className="trace-header-actions">
              {isStreaming && (
                <span className="streaming-indicator">
                  <Loader2 size={14} className="spin" />
                  Streaming live...
                </span>
              )}
              {sessionId && !isStreaming && (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={handleToggleCheckpoint}
                  disabled={loadingCheckpoint}
                >
                  <Database size={14} />
                  {loadingCheckpoint ? "Loading..." : "Checkpoint State"}
                  {showCheckpoint ? (
                    <ChevronUp size={14} />
                  ) : (
                    <ChevronDown size={14} />
                  )}
                </button>
              )}
            </div>
          </div>

          {showCheckpoint && checkpointState && (
            <pre className="checkpoint-box">
              {JSON.stringify(checkpointState, null, 2)}
            </pre>
          )}

          <div className="timeline">
            {steps.map((step, index) => {
              const sources = step.metadata?.sources ?? [];
              return (
                <div key={`${step.agent_node}-${index}`} className="timeline-step">
                  <div className="step-header">
                    <span className={`node-badge node-${step.agent_node}`}>
                      {NODE_LABELS[step.agent_node] ?? step.agent_node}
                    </span>
                    <span className="step-index">Step {index + 1}</span>
                  </div>
                  <div className="step-content">{step.content}</div>
                  {sources.length > 0 && (
                    <div className="sources-row">
                      <span className="sources-label">
                        <FileSearch size={13} />
                        ChromaDB Sources:
                      </span>
                      {sources.map((src, sIdx) => (
                        <span
                          key={`${src.document_id}-${src.chunk_index}-${sIdx}`}
                          className="source-chip"
                          title={src.excerpt}
                        >
                          {src.filename} (chunk {src.chunk_index})
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}

      {finalReport && (
        <section className="card report-card">
          <div className="section-header">
            <h2 className="section-title">
              <CheckCircle2 size={18} className="success-icon" />
              Final Research Report
            </h2>
            {sessionId && (
              <span className="mono-id">Session: {sessionId.slice(0, 8)}</span>
            )}
          </div>
          <div className="markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {finalReport}
            </ReactMarkdown>
          </div>
        </section>
      )}
    </div>
  );
}
