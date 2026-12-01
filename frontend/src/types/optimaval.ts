export type SecurityMode = "secure"; // Keep graph selection distinct from thinking preferences.
export type ThinkingMode = "off" | "low" | "high" | "max"; // Match supported provider effort settings.
export type MemoryType = "semantic" | "episodic" | "procedural"; // Expose only canonical memory categories.
export type ReviewAction = {
  id: string;
  name: string;
  args: Record<string, unknown>;
  description: string;
}; // Bind decisions to durable interrupt identifiers.
export type DisplayMessage = {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  images?: { url: string }[]; // Verified inline images remain private to the conversation.
  name?: string;
  tool_call_id?: string;
  status?: string;
  decision?: string | null;
  sources?: string[];
  tool_calls?: { id: string; name: string; args: Record<string, unknown> }[];
}; // Keep provider internals outside rendered messages.
export type UsageCall = {
  phase: string;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  estimated: boolean;
  input_token_details?: Record<string, number>;
  output_token_details?: Record<string, number>;
}; // Preserve unavailable measurements as null.
export type Diagnostics = {
  run_id?: string;
  secure: boolean;
  model_calls: number;
  tool_calls: number;
  summary_calls?: number;
  calls: UsageCall[];
  updated_at?: string;
  context?: {
    estimated_input_tokens: number;
    capacity_tokens: number | null;
    percentage: number | null;
    summarization_threshold_percentage: number;
    estimated: true;
  };
}; // Separate context size and completed usage.
export type AgentState = {
  messages?: Record<string, unknown>[];
  display_history?: DisplayMessage[];
  diagnostics?: Diagnostics;
}; // Retain compatibility with older checkpoints.
export type MemoryRecord = {
  type: MemoryType;
  description: string;
  entries: Record<string, string>;
  entry_count: number;
  updated_at: string | null;
}; // Keep entries read only.
export type MemoryResponse = {
  memories: MemoryRecord[];
  pending: boolean;
  reflection_delay_seconds: number;
}; // Explain delayed extraction.
export type UploadedDocument = {
  document_id: string;
  filename: string;
  visibility: "public" | "private";
  status: string;
  size_bytes: number | null;
  chunk_count: number;
  created_at: string;
  updated_at: string;
  error: string | null;
}; // List file metadata only.
export type DocumentsResponse = {
  documents: UploadedDocument[];
  limits: Record<string, number>;
}; // Use server-owned upload limits.
export type AccountUsage = {
  tokens: {
    limit: number;
    window_seconds: number;
    used: number;
    reserved: number;
    remaining: number;
    reset_at: string | null;
  };
  concurrency: {
    scope: string;
    account_active: number;
    account_limit: number;
    global_active: number;
    global_limit: number;
  };
  limits: { model_calls: number; tool_calls: number };
  background_usage: string;
}; // Keep policy and measurements distinct.
