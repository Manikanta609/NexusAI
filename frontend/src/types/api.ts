export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  database: string;
}

export interface RetrievedSource {
  document_id: string;
  filename: string;
  chunk_index: number;
  excerpt: string;
}

export interface MessageMetadata {
  plan?: string[];
  iteration?: number;
  sources?: RetrievedSource[];
  is_approved?: boolean;
  feedback?: string;
  report_length?: number;
  [key: string]: unknown;
}

export interface MessageRead {
  id: string;
  session_id: string;
  role: string;
  agent_node: string | null;
  content: string;
  metadata: MessageMetadata | null;
  created_at: string;
}

export interface SessionRead {
  id: string;
  title: string;
  initial_query: string;
  status: string;
  final_report: string | null;
  langgraph_thread_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionDetailRead extends SessionRead {
  messages: MessageRead[];
}

export interface SessionStateRead {
  session_id: string;
  thread_id: string | null;
  checkpoint_id: string | null;
  next_nodes: string[];
  values: Record<string, unknown>;
}

export interface DocumentRead {
  id: string;
  session_id: string | null;
  filename: string;
  content_type: string;
  status: string;
  chunk_count: number;
  chroma_collection: string;
  error_message: string | null;
  created_at: string;
}

export interface AgentStepItem {
  agent_node: string;
  content: string;
  metadata: MessageMetadata | null;
}

export interface SessionStartedPayload {
  session_id: string;
  title: string;
  status: string;
  langgraph_thread_id: string;
}

export interface AgentStepPayload {
  session_id: string;
  agent_node: string;
  content: string;
  metadata: MessageMetadata | null;
}

export interface CompletedPayload {
  session_id: string;
  title: string;
  status: string;
  langgraph_thread_id: string;
  final_report: string;
}

export interface ErrorPayload {
  session_id?: string;
  detail: string;
}
