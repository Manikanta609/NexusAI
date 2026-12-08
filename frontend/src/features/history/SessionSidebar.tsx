import { Plus, Trash2 } from "lucide-react";
import type { SessionRead } from "../../types/api";

interface SessionSidebarProps {
  sessions: SessionRead[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  onDeleteSession: (sessionId: string) => void;
  onNewResearch: () => void;
}

export function SessionSidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onDeleteSession,
  onNewResearch,
}: SessionSidebarProps) {
  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div>
          <h1 className="brand">NEXUS AI</h1>
          <p className="brand-subtitle">Agentic Research Platform</p>
        </div>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={onNewResearch}
          title="Start new research"
        >
          <Plus size={16} />
          New
        </button>
      </div>

      <div className="sidebar-section-label">Research History (PostgreSQL)</div>

      <div className="session-list">
        {sessions.length === 0 ? (
          <p className="empty-muted">No saved research sessions yet.</p>
        ) : (
          sessions.map((session) => {
            const isActive = session.id === activeSessionId;
            return (
              <div
                key={session.id}
                className={`session-item ${isActive ? "active" : ""}`}
                onClick={() => onSelectSession(session.id)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    onSelectSession(session.id);
                  }
                }}
              >
                <div className="session-item-main">
                  <div className="session-title">{session.title}</div>
                  <div className="session-meta">
                    <span className={`status-pill status-${session.status}`}>
                      {session.status}
                    </span>
                    <span>
                      {new Date(session.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Delete session"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteSession(session.id);
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
