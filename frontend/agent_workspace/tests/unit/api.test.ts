import { afterEach, beforeEach, expect, test, vi } from "vitest"; // Test behavior at the transport boundary.
import { authApi, request, setAccessToken } from "../../../src/lib/api"; // Exercise production token and error handling.
import { formatMoney, hundredths, orderPreview } from "../../../src/lib/money"; // Verify exact values rather than duplicating implementation.

beforeEach((): void => { sessionStorage.clear(); setAccessToken(null); }); // Isolate accounts across tests.
afterEach((): void => { vi.unstubAllGlobals(); }); // Restore the real browser environment.

test("protected requests send the bearer header and no cookies", async (): Promise<void> => { // Keep identity in one supported header.
  const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 })); // Substitute only network transport.
  vi.stubGlobal("fetch", fetcher); setAccessToken("synthetic-test-token"); // Use a non-secret synthetic token.
  await request("/api/auth/me"); // Execute the production request function.
  const options = fetcher.mock.calls[0][1]; // Inspect the actual outgoing options.
  expect(options?.headers).toMatchObject({ Authorization: "Bearer synthetic-test-token" }); // Preserve the contract.
  expect(options?.credentials).toBe("omit"); // Send no cross-origin cookies.
}); // End bearer check.

test("failed login preserves the safe error and sends no unrelated token", async (): Promise<void> => { // Keep password failures visible without leaking credentials.
  const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ detail: { code: "invalid_credentials", message: "Invalid email or password." } }), { status: 401 })); // Return the documented failure envelope.
  vi.stubGlobal("fetch", fetcher); setAccessToken("old-account-token"); // Simulate a previous tab session.
  await expect(authApi.login("test@example.com", "wrong-password", "customer")).rejects.toMatchObject({ status: 401, code: "invalid_credentials", message: "Invalid email or password." }); // Preserve safe domain details.
  expect(fetcher.mock.calls[0][1]?.headers).not.toHaveProperty("Authorization"); // Do not send another identity on public login.
}); // End credential failure check.

test("responses from a previous account are discarded", async (): Promise<void> => { // Prevent stale reads from leaking across account switches.
  let finish: (response: Response) => void = (): void => undefined; // Hold one pending transport response.
  vi.stubGlobal("fetch", vi.fn((): Promise<Response> => new Promise((resolve) => { finish = resolve; }))); // Delay a real request boundary.
  setAccessToken("account-one"); const pending = request("/api/orders"); // Start as the first account.
  setAccessToken("account-two"); finish(new Response(JSON.stringify({ orders: [{ order_id: 1 }] }), { status: 200 })); // Complete after switching accounts.
  await expect(pending).rejects.toMatchObject({ name: "AbortError" }); // Never expose the old records to a component.
}); // End stale response check.

test("expired credentials clear the tab and publish one expiry event", async (): Promise<void> => { // Connect invalid-token responses to provider cleanup.
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: { code: "invalid_token", message: "A valid access token is required." } }), { status: 401 }))); // Return an expired-token result.
  const expired = vi.fn(); window.addEventListener("cd:unauthorized", expired); setAccessToken("expired-synthetic-token"); // Observe cleanup without storing real credentials.
  await expect(request("/api/auth/me")).rejects.toMatchObject({ status: 401 }); // Preserve the failure status.
  expect(sessionStorage.length).toBe(0); expect(expired).toHaveBeenCalledOnce(); // Clear local authentication exactly once.
  window.removeEventListener("cd:unauthorized", expired); // Release the test listener.
}); // End expiry check.

test("an old 401 decoded after switching accounts cannot clear the new token", async (): Promise<void> => { // Cover the body-decoding boundary as well as fetch completion.
  let decode: (payload: unknown) => void = (): void => undefined; // Hold the old response body.
  const response: Response = new Response(null, { status: 401 }); // Simulate headers already received for the old account.
  response.json = (): Promise<unknown> => new Promise((resolve) => { decode = resolve; }); // Delay only JSON decoding.
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response)); // Keep the transport deterministic.
  setAccessToken("account-one"); const pending: Promise<unknown> = request("/api/auth/me"); // Begin the old protected request.
  await Promise.resolve(); setAccessToken("account-two"); decode({ detail: { code: "invalid_token", message: "Expired old token." } }); // Change identity while the body is pending.
  await expect(pending).rejects.toMatchObject({ name: "AbortError" }); // Ignore the obsolete authentication failure.
  expect(sessionStorage.getItem("cd_access_token_v1")).toBe("account-two"); // Retain the new authenticated session.
}); // End delayed-body isolation check.

test("validation errors retain field locations without retrying a write", async (): Promise<void> => { // Keep failed forms editable.
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: [{ loc: ["body", "receiver_phone"], msg: "Use ten digits.", type: "string_pattern_mismatch" }] }), { status: 422 })); // Use a standard validation array.
  vi.stubGlobal("fetch", fetcher); // Substitute the transport once.
  await expect(request("/api/orders", { method: "POST", body: {} })).rejects.toMatchObject({ message: "receiver_phone: Use ten digits." }); // Display a useful correction.
  expect(fetcher).toHaveBeenCalledOnce(); // Never duplicate an uncertain write.
}); // End validation check.

test("money previews and formatting preserve exact decimal amounts", (): void => { // Cover fractions and integers beyond Number's safe precision.
  expect(orderPreview("100000.00", 1)).toBe("130000.00"); // Reuse the agreed checkout example.
  expect(hundredths("9007199254740993.25")).toBe(900719925474099325n); // Preserve a value that binary Number cannot represent exactly.
  expect(formatMoney("123.45")).toBe("123,45 VND"); // Retain nonzero fractional dong.
}); // End exact-money check.
