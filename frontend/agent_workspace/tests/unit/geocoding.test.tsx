import { act, cleanup, renderHook } from "@testing-library/react"; // Exercise the real account-scoped controller.
import { afterEach, beforeEach, expect, test, vi } from "vitest"; // Control asynchronous provider responses.
import { useAgentLocation } from "../../../src/hooks/useAgentLocation"; // Keep native context preparation under test.
import { reverseLocation, type ResolvedLocation } from "../../../src/lib/location"; // Mock only the provider boundary.
import { ApiError } from "../../../src/lib/api"; // Preserve safe server failure categories.

vi.mock("../../../src/lib/location", () => ({ reverseLocation: vi.fn() })); // Never consume a live provider quota.
const resolved: ResolvedLocation = { address: "Hoàn Kiếm, Hanoi, Vietnam", result_type: "district", distance_metres: 12 }; // Use one synthetic mapped place.

beforeEach((): void => { // Begin each scenario with a successful device reading.
  vi.stubGlobal("isSecureContext", true); // Simulate localhost.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition: vi.fn((ok: PositionCallback): void => ok({ coords: { latitude: 21, longitude: 105, accuracy: 75 }, timestamp: Date.now() } as GeolocationPosition)) } }); // Never acquire real device coordinates.
  vi.mocked(reverseLocation).mockReset().mockResolvedValue(resolved); // Isolate provider responses.
}); // End controlled acquisition setup.
afterEach((): void => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); }); // Discard session state and timers.

test("one address is reused with its device accuracy until the reading expires", async (): Promise<void> => { // Keep lookup frequency tied to readings.
  vi.useFakeTimers(); // Advance expiry without waiting.
  const { result } = renderHook(() => useAgentLocation(1)); // Start disabled.
  expect(reverseLocation).not.toHaveBeenCalled(); // Rendering cannot initiate provider access.
  await act(async (): Promise<void> => { await result.current.share(); }); // Resolve the first explicit reading.
  expect(result.current.read()).toContain(resolved.address); // Supply a human-readable place to native context.
  expect(result.current.read()).toContain("accuracy 75 metres"); // Preserve device accuracy separately.
  expect(result.current.read()).toContain("mapped result distance 12 metres"); // Describe provider distance honestly.
  expect(result.current.location?.address).toBe(resolved.address); // Publish normalized Settings data.
  await result.current.prepare(); // Reuse fresh data.
  expect(reverseLocation).toHaveBeenCalledTimes(1); // Avoid lookup per message.
  act((): void => { vi.advanceTimersByTime(16 * 60 * 1000); }); // Expire the reading.
  await act(async (): Promise<void> => { await result.current.prepare(); }); // Resolve once before a deliberate submission.
  expect(reverseLocation).toHaveBeenCalledTimes(2); // Exactly one lookup for each reading.
}); // End successful lifecycle coverage.

test("pending lookup is shared by submissions and cancellation rejects its late result", async (): Promise<void> => { // Protect drafts and revocation while geocoding.
  let finish!: (value: ResolvedLocation) => void; // Hold a late provider response deliberately.
  vi.mocked(reverseLocation).mockImplementation(() => new Promise((resolve): void => { finish = resolve; })); // Keep lookup pending.
  const { result } = renderHook(() => useAgentLocation(1)); // Begin account sharing off.
  let acquisition!: Promise<string | null>; // Observe cancellation without waiting for the provider.
  act((): void => { acquisition = result.current.share(); }); // Device succeeds and provider remains pending.
  expect(result.current.enabled).toBe(true); // Provider failure cannot undo successful browser consent.
  expect(result.current.resolving).toBe(true); // Distinguish lookup progress from permission.
  const prepared: Promise<string | null> = result.current.prepare(); // Join the pending lookup.
  expect(reverseLocation).toHaveBeenCalledTimes(1); // Do not duplicate provider work.
  const signal: AbortSignal = vi.mocked(reverseLocation).mock.calls[0][2]; // Observe the actual request signal.
  act((): void => { result.current.clear(); }); // Revoke while awaiting the address.
  expect(signal.aborted).toBe(true); // Cancel HTTP transport.
  expect(await acquisition).toBeNull(); expect(await prepared).toBeNull(); // Release any waiting submission without location.
  await act(async (): Promise<void> => { finish(resolved); }); // Simulate a provider that ignores cancellation.
  expect(result.current.read()).toBeNull(); expect(result.current.location).toBeNull(); // Never restore revoked data.
}); // End cancellation coverage.

test("lookup failure keeps fresh coordinates and does not retry the same reading", async (): Promise<void> => { // Keep chat usable without an invented address.
  vi.mocked(reverseLocation).mockRejectedValue(new ApiError(503, "location_provider_rate_limit", "The address service has reached its request limit.")); // Simulate provider quota accurately.
  const { result } = renderHook(() => useAgentLocation(1)); // Begin a synthetic session.
  await act(async (): Promise<void> => { await result.current.share(); }); // Acquire a valid device reading.
  expect(result.current.enabled).toBe(true); // Keep sharing opted in.
  expect(result.current.lookupError).toContain("request limit"); // Show a distinct readable failure.
  expect(await result.current.prepare()).toContain("Place name unavailable"); // Use only fresh coordinate context.
  expect(result.current.location?.address).toBeUndefined(); // Do not invent a location name.
  expect(reverseLocation).toHaveBeenCalledTimes(1); // Reuse fallback for this reading.
}); // End fallback coverage.

test("account changes abort lookup and discard a late resolved address", async (): Promise<void> => { // Prevent cross-account location leaks.
  let finish!: (value: ResolvedLocation) => void; // Deliver an old response after switching.
  vi.mocked(reverseLocation).mockImplementation(() => new Promise((resolve): void => { finish = resolve; })); // Hold provider completion.
  const { result, rerender } = renderHook(({ account }: { account: number }) => useAgentLocation(account), { initialProps: { account: 1 } }); // Begin the first account.
  let acquisition!: Promise<string | null>; // Observe old session cleanup.
  act((): void => { acquisition = result.current.share(); }); // Start lookup with consent.
  const signal: AbortSignal = vi.mocked(reverseLocation).mock.calls[0][2]; // Capture the old account's transport.
  rerender({ account: 2 }); // Change verified identity.
  expect(signal.aborted).toBe(true); expect(await acquisition).toBeNull(); // Cancel all old work.
  await act(async (): Promise<void> => { finish(resolved); }); // Deliver the stale address.
  expect(result.current.read()).toBeNull(); expect(result.current.enabled).toBe(false); // Start the new account off.
}); // End account isolation coverage.
