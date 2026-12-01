import { agentBaseUrl, request } from "./api"; // Use the agent origin without eagerly loading the native chat client.

export type ResolvedLocation = { address: string; result_type: string | null; distance_metres: number | null }; // Match the normalized agent endpoint.

export function reverseLocation(latitude: number, longitude: number, signal: AbortSignal): Promise<ResolvedLocation> { // Keep provider credentials entirely on the backend.
  return request<ResolvedLocation>("/api/optimaval/location/reverse", { method: "POST", body: { latitude, longitude }, signal }, agentBaseUrl); // Make one authenticated request with cancellation.
} // End reverse-geocoding adapter.
