import type { Account, AccountRole, AddressFormPayload, ComplaintRecord, ComplaintRequest, ItemFormPayload, ItemRecord, OrderRecord, OrderRequest, ProcessStatus, Product, SavedAddress, StoreRecord } from "../types"; // Match backend contracts.
import { productView } from "./images"; // Adapt images only for presentation.

const TOKEN_KEY = "cd_access_token_v1"; // Never persist passwords or account authority.
const configured: string | undefined = import.meta.env.VITE_API_BASE_URL; // Vite exposes only this public backend origin.
export const baseUrl: string = (configured || (import.meta.env.DEV ? "http://127.0.0.1:2024" : "")).replace(/\/$/, ""); // Never use localhost silently in a production build.
if (!baseUrl || (import.meta.env.PROD && (!baseUrl.startsWith("https://") || /https:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(baseUrl)))) throw new Error("Set VITE_API_BASE_URL to the HTTPS backend origin before building for deployment."); // Fail visibly on unsafe production configuration.
export const agentBaseUrl: string = (import.meta.env.VITE_AGENT_API_BASE_URL || baseUrl).replace(/\/$/, ""); // Standalone development can use a second origin.
if (import.meta.env.PROD && (!agentBaseUrl.startsWith("https://") || /https:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/.test(agentBaseUrl))) throw new Error("Set VITE_AGENT_API_BASE_URL to a public HTTPS origin."); // Combined deployments inherit the main origin.
let sessionVersion = 0; // Invalidate requests accepted under a previous account.

export class ApiError extends Error { // Preserve safe backend errors for forms.
  constructor(public status: number, public code: string, message: string) { super(message); } // Keep status and machine code separate from user text.
} // End error type.

export function accessToken(): string | null { return sessionStorage.getItem(TOKEN_KEY); } // Keep credentials within the current browser tab.
export function setAccessToken(token: string | null): void { // Change identity and invalidate stale protected responses.
  sessionVersion += 1; // Old account requests may no longer update the screen.
  if (token) sessionStorage.setItem(TOKEN_KEY, token); else sessionStorage.removeItem(TOKEN_KEY); // Logout discards the credential.
} // End token management.

export async function sessionFetch(input: RequestInfo | URL, options: RequestInit = {}): Promise<Response> { // Give the native graph client the same credential lifecycle.
  const version: number = sessionVersion; // Capture the originating account generation.
  const response: Response = await fetch(input, { ...options, credentials: "omit" }); // Stream without cookies or automatic write retries.
  if (version !== sessionVersion || options.signal?.aborted) throw new DOMException("The account changed.", "AbortError"); // Reject another account's late stream handshake.
  if (response.status === 401) { setAccessToken(null); window.dispatchEvent(new Event("cd:unauthorized")); } // Clear protected state on native endpoint expiry.
  return response; // The feature hook also guards decoded events by the captured token.
} // End shared graph transport.

export type Options = { method?: string; body?: unknown; public?: boolean; signal?: AbortSignal }; // Keep request behavior explicit.
export async function request<T>(path: string, options: Options = {}, origin: string = baseUrl): Promise<T> { // Execute one request without automatic write retries.
  const version: number = sessionVersion; // Capture the originating account generation.
  const headers: Record<string, string> = { Accept: "application/json" }; // Request the declared media type.
  const multipart: boolean = options.body instanceof FormData; // Let the browser provide the multipart boundary.
  if (options.body !== undefined && !multipart) headers["Content-Type"] = "application/json"; // Avoid unnecessary GET preflight headers.
  const token: string | null = options.public ? null : accessToken(); // Public login must not send an unrelated account token.
  if (token) headers.Authorization = `Bearer ${token}`; // Use the shared bearer contract.
  let response: Response; // Preserve network failures separately from domain failures.
  try { response = await fetch(`${origin}${path}`, { method: options.method || "GET", headers, body: options.body === undefined ? undefined : multipart ? options.body as FormData : JSON.stringify(options.body), signal: options.signal, credentials: "omit" }); } // Send no cross-site cookies.
  catch (error: unknown) { if (error instanceof DOMException && error.name === "AbortError") throw error; throw new ApiError(0, "network_error", "Cannot reach the backend. Check the connection and try again."); } // Keep submitted credentials out of error messages.
  if ((!options.public && version !== sessionVersion) || options.signal?.aborted) throw new DOMException("The account changed.", "AbortError"); // Ignore stale account responses.
  const payload: unknown = response.status === 204 ? undefined : await response.json().catch(() => undefined); // Support empty successful responses.
  if ((!options.public && version !== sessionVersion) || options.signal?.aborted) throw new DOMException("The account changed.", "AbortError"); // Account changes during JSON decoding must not apply stale data or a stale 401.
  if (!response.ok) { // Decode the two documented error envelopes.
    const detail = (payload as { detail?: { code?: string; message?: string } | { loc?: string[]; msg?: string }[] } | undefined)?.detail; // Treat external data as optional.
    const message: string = Array.isArray(detail) ? detail.map((field) => `${field.loc?.slice(1).join(".") || "Input"}: ${field.msg}`).join("; ") : detail?.message || "The request failed. Please try again."; // Preserve useful validation locations.
    if (response.status === 401 && !options.public) { setAccessToken(null); window.dispatchEvent(new Event("cd:unauthorized")); } // Clear protected state when a token expires.
    throw new ApiError(response.status, Array.isArray(detail) ? "validation_error" : detail?.code || "request_failed", message); // Let each form keep its values.
  } // End safe failure handling.
  return payload as T; // Validate the wire contract through backend schemas and integration tests.
} // End shared transport.

export function query(values: Record<string, string | number | undefined | null>): string { // Build encoded query parameters.
  const parameters = new URLSearchParams(); // Preserve spaces and special characters.
  for (const [key, value] of Object.entries(values)) if (value !== undefined && value !== null && value !== "") parameters.set(key, String(value)); // Omit absent filters.
  return parameters.size ? `?${parameters}` : ""; // Avoid empty trailing query markers.
} // End query encoding.

type TokenResponse = { access_token: string; token_type: "bearer"; expires_in: number; account: Account }; // Share login and registration results.
export type CatalogResult = { items: Product[]; total: number; page: number; page_size: number; total_pages: number }; // Preserve server pagination.
export const authApi = { // Keep portal role in the path rather than a trusted request field.
  login: (email: string, password: string, role: AccountRole): Promise<TokenResponse> => request(`/api/auth/${role}/login`, { method: "POST", public: true, body: { email, password } }), // Verify the password on the backend.
  register: (body: { name: string; email: string; password: string; store_name?: string }, role: AccountRole): Promise<TokenResponse> => request(`/api/auth/${role}/register`, { method: "POST", public: true, body }), // Allocate all identities in PostgreSQL.
  me: (signal?: AbortSignal): Promise<Account> => request("/api/auth/me", { signal }), // Restore authoritative account state.
  logout: (): Promise<void> => request("/api/auth/logout", { method: "POST" }), // Confirm client-side credential disposal.
}; // End authentication client.
export const catalogApi = { // Public queries never require a token.
  stores: (q = "", signal?: AbortSignal): Promise<{ stores: StoreRecord[]; total: number }> => request(`/api/stores${query({ q })}`, { public: true, signal }), // Search actual store names.
  items: async (parameters: Record<string, string | number | undefined | null>, signal?: AbortSignal): Promise<CatalogResult> => { const result = await request<Omit<CatalogResult, "items"> & { items: ItemRecord[] }>(`/api/items${query(parameters)}`, { public: true, signal }); return { ...result, items: result.items.map(productView) }; }, // Adapt only images after server-side filtering.
  item: async (id: number, signal?: AbortSignal): Promise<Product> => productView(await request<ItemRecord>(`/api/items/${id}`, { public: true, signal })), // Refresh live stock and price.
}; // End catalog client.
export const addressApi = { // Scope ownership on the backend.
  list: (signal?: AbortSignal): Promise<{ addresses: SavedAddress[] }> => request("/api/customer/addresses", { signal }), // Load current saved addresses.
  create: (body: AddressFormPayload): Promise<SavedAddress> => request("/api/customer/addresses", { method: "POST", body }), // Omit account identifiers.
  update: (id: number, body: AddressFormPayload): Promise<SavedAddress> => request(`/api/customer/addresses/${id}`, { method: "PUT", body }), // Preserve historical order snapshots.
  remove: (id: number): Promise<void> => request(`/api/customer/addresses/${id}`, { method: "DELETE" }), // Return no body.
  default: (id: number, is_default: boolean): Promise<unknown> => request(`/api/customer/addresses/${id}/default`, { method: "PATCH", body: { is_default } }), // Require explicit default toggling.
}; // End address client.
export const orderApi = { // Keep customer payment separate from seller fulfillment.
  list: (signal?: AbortSignal): Promise<{ orders: OrderRecord[]; total: number }> => request("/api/orders", { signal }), // Return owned orders only.
  detail: (id: number): Promise<OrderRecord> => request(`/api/orders/${id}`), // Refresh details before display.
  create: (body: OrderRequest): Promise<OrderRecord> => request("/api/orders", { method: "POST", body }), // Send identifiers, quantities, and shipping details only.
  pay: (id: number): Promise<{ wallet_balance_vnd: string }> => request(`/api/orders/${id}/confirm-payment`, { method: "POST" }), // Debit the stored total once.
  cancel: (id: number): Promise<{ wallet_balance_vnd: string }> => request(`/api/orders/${id}/cancel`, { method: "PATCH" }), // Restore stock and any completed payment.
}; // End order client.
export const complaintApi = { // Submit all complaint types without an agent run.
  list: (signal?: AbortSignal): Promise<{ complaints: ComplaintRecord[]; total: number }> => request("/api/complaints", { signal }), // Load subtype and transaction details.
  detail: (id: number): Promise<ComplaintRecord> => request(`/api/complaints/${id}`), // Inspect one owned request.
  create: (body: ComplaintRequest): Promise<ComplaintRecord> => request("/api/complaints", { method: "POST", body }), // Let the server compute refund amounts.
}; // End complaint client.
export const sellerApi = { // Derive store scope solely from verified backend identity.
  store: (signal?: AbortSignal): Promise<{ store_id: number; name: string; address: string | null; seller_notes: string | null }> => request("/api/seller/store", { signal }), // Load private store metadata.
  items: async (signal?: AbortSignal): Promise<Product[]> => (await request<{ items: ItemRecord[] }>("/api/seller/items", { signal })).items.map(productView), // Preserve original image URLs.
  createItem: async (body: ItemFormPayload): Promise<Product> => productView(await request<ItemRecord>("/api/seller/items", { method: "POST", body })), // Bind store_id on the server.
  updateItem: (id: number, body: Partial<ItemFormPayload>): Promise<unknown> => request(`/api/seller/items/${id}`, { method: "PATCH", body }), // Send writable columns only.
  deleteItem: (id: number): Promise<void> => request(`/api/seller/items/${id}`, { method: "DELETE" }), // Surface historical-order conflicts.
  orders: (signal?: AbortSignal): Promise<{ orders: OrderRecord[]; total: number }> => request("/api/seller/orders", { signal }), // Load seller-owned orders independently.
  advance: (id: number, status: "shipped" | "delivered"): Promise<unknown> => request(`/api/seller/orders/${id}/status`, { method: "PATCH", body: { status } }), // Never confirm customer payment.
  complaints: (signal?: AbortSignal): Promise<{ complaints: ComplaintRecord[]; total: number }> => request("/api/seller/complaints", { signal }), // Keep tenant filtering on the backend.
  refunds: (signal?: AbortSignal): Promise<{ refunds: ComplaintRecord[]; total: number }> => request("/api/seller/refunds", { signal }), // Display actual recorded refunds.
  review: (id: number, decision: Extract<ProcessStatus, "approved" | "rejected">): Promise<unknown> => request(`/api/seller/complaints/${id}/review`, { method: "PATCH", body: { decision } }), // Credit approved refunds once.
}; // End seller client.
