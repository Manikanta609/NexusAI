import { useCallback, useEffect, useState } from "react";
import { BookOpen, Sparkles } from "lucide-react";
import { listDocuments } from "./api/documentsApi";
import {
  deleteSession,
  fetchHealth,
  getSession,
  listSessions,
} from "./api/sessionsApi";
import { SessionSidebar } from "./features/history/SessionSidebar";
import { KnowledgeBase } from "./features/knowledge/KnowledgeBase";
import { ResearchWorkspace } from "./features/research/ResearchWorkspace";
import { useResearchStream } from "./hooks/useResearchStream";
import type { DocumentRead, HealthResponse, SessionRead } from "./types/api";

type ActiveTab = "research" | "knowledge";

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("research");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [sessions, setSessions] = useState<SessionRead[]>([]);
  const [documents, setDocuments] = useState<DocumentRead[]>([]);

  const refreshSessions = useCallback(async () => {
    try {
      const data = await listSessions();
      setSessions(data);
    } catch {
      // Handled by health badge if backend is offline
    }
  }, []);

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await listDocuments();
      setDocuments(data);
    } catch {
      // Handled by health badge if backend is offline
    }
  }, []);

  const stream = useResearchStream(refreshSessions);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
    void refreshSessions();
    void refreshDocuments();
  }, [refreshSessions, refreshDocuments]);

  const handleSelectSession = async (id: string) => {
    try {
      const detail = await getSession(id);
      stream.loadSession(detail);
      setActiveTab("research");
    } catch {
      // Ignore transient load error
    }
  };

  const handleDeleteSession = async (id: string) => {
    await deleteSession(id);
    if (stream.sessionId === id) {
      stream.reset();
    }
    await refreshSessions();
  };

  const handleNewResearch = () => {
    stream.reset();
    setActiveTab("research");
  };

  return (
    <div className="app-shell">
      <SessionSidebar
        sessions={sessions}
        activeSessionId={stream.sessionId}
        onSelectSession={handleSelectSession}
        onDeleteSession={handleDeleteSession}
        onNewResearch={handleNewResearch}
      />

      <main className="main-area">
        <header className="topbar">
          <div className="tab-group">
            <button
              type="button"
              className={`tab-btn ${activeTab === "research" ? "active" : ""}`}
              onClick={() => setActiveTab("research")}
            >
              <Sparkles size={16} />
              Research Workspace
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === "knowledge" ? "active" : ""}`}
              onClick={() => setActiveTab("knowledge")}
            >
              <BookOpen size={16} />
              Knowledge Base ({documents.length})
            </button>
          </div>

          <div className="health-badge">
            <span
              className={`health-dot ${
                health?.database === "connected" ? "online" : "offline"
              }`}
            />
            {health
              ? `API: ${health.status} · Postgres: ${health.database}`
              : "Backend unreachable"}
          </div>
        </header>

        <div className="main-content">
          {activeTab === "research" ? (
            <ResearchWorkspace
              key={stream.sessionId ?? "new"}
              status={stream.status}
              sessionId={stream.sessionId}
              query={stream.query}
              steps={stream.steps}
              finalReport={stream.finalReport}
              error={stream.error}
              onStartResearch={stream.startResearch}
              onAbort={stream.abort}
            />
          ) : (
            <KnowledgeBase
              documents={documents}
              onRefresh={refreshDocuments}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
