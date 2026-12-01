import { Client } from "@langchain/langgraph-sdk"; // Use native thread, stream, and resume operations.
import { accessToken, agentBaseUrl as baseUrl, request as sharedRequest, sessionFetch, type Options } from "./api"; // Share account expiry and public backend configuration.
import type {
  AccountUsage,
  AgentState,
  Diagnostics,
  DocumentsResponse,
  MemoryResponse,
  MemoryType,
  UploadedDocument,
} from "../types/optimaval"; // Match protected endpoint responses.

function request<T>(path: string, options: Options = {}): Promise<T> { return sharedRequest<T>(path, options, baseUrl); } // Keep agent management on its configured origin.

export function agentClient(): Client<AgentState> {
  // Construct a client bound to the current browser-tab credential.
  const token: string | null = accessToken(); // Never read provider secrets in the browser.
  return new Client<AgentState>({
    apiUrl: baseUrl,
    apiKey: null,
    streamProtocol: "legacy",
    defaultHeaders: token ? { Authorization: `Bearer ${token}` } : {},
    callerOptions: { maxRetries: 0, fetch: sessionFetch },
    onRequest: (_url: URL, init: RequestInit): RequestInit => ({
      ...init,
      credentials: "omit",
    }),
  }); // Disable write retries and preserve the pinned server protocol.
} // End native client factory.

export const optimavalApi = {
  // Protect all account-specific management through the shared verifier.
  usage: (signal?: AbortSignal): Promise<AccountUsage> =>
    request("/api/optimaval/usage", { signal }), // Read exact account counters and aggregate Secure leases.
  diagnostics: (
    thread: string,
    signal?: AbortSignal,
  ): Promise<{
    thread_id: string;
    status: string;
    diagnostics: Diagnostics | null;
  }> =>
    request(
      `/api/optimaval/threads/${encodeURIComponent(thread)}/diagnostics`,
      { signal },
    ), // Check ownership server side.
  memory: (signal?: AbortSignal): Promise<MemoryResponse> =>
    request("/api/optimaval/memory", { signal }), // Read exactly three canonical buckets.
  clearMemory: (type: MemoryType): Promise<void> =>
    request(`/api/optimaval/memory/${type}`, { method: "DELETE" }), // Clear one complete type.
  documents: (signal?: AbortSignal): Promise<DocumentsResponse> =>
    request("/api/optimaval/documents", { signal }), // Read only the seller's own file list.
  upload: (
    file: File,
    visibility: "public" | "private",
  ): Promise<UploadedDocument & { reused: boolean }> => {
    const body = new FormData();
    body.append("file", file);
    body.append("visibility", visibility);
    return request("/api/optimaval/documents", { method: "POST", body });
  }, // Retain the selected file after failure.
  deleteDocument: (id: string): Promise<void> =>
    request(`/api/optimaval/documents/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }), // Never accept an owner in the request.
}; // End protected management client.
