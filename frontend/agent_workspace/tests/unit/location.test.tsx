import { act, cleanup, renderHook } from "@testing-library/react"; // Exercise actual session location behavior.
import { afterEach, beforeEach, expect, test, vi } from "vitest"; // Isolate browser permissions and time.
vi.mock("../../../src/lib/location", () => ({ reverseLocation: vi.fn().mockResolvedValue({ address: "Hoàn Kiếm, Hanoi, Vietnam", result_type: "district", distance_metres: 12 }) })); // Keep unit tests independent of provider quota.
import { useAgentLocation } from "../../../src/hooks/useAgentLocation"; // Test production permission handling.

beforeEach((): void => {
  vi.stubGlobal("isSecureContext", true);
}); // Simulate the secure local frontend.
afterEach((): void => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
}); // Release permissions and expiration timers.

test("manual place expires and cannot cross account changes", (): void => {
  // Keep location current and account-scoped.
  vi.useFakeTimers(); // Advance fifteen minutes without waiting.
  const { result, rerender } = renderHook(
    ({ account }: { account: number }) => useAgentLocation(account),
    { initialProps: { account: 1 } },
  ); // Use synthetic account identities.
  act((): void => result.current.setManual("  Hanoi  ")); // Share a place deliberately.
  expect(result.current.value).toBe("User-entered current place: Hanoi"); // Normalize bounded user text.
  act((): void => vi.advanceTimersByTime(15 * 60 * 1000)); // Expire the active fix.
  expect(result.current.expired).toBe(true);
  expect(result.current.value).toBeNull(); // Stop sending old location as current.
  act((): void => result.current.refresh()); // Let the user explicitly confirm the manual place again.
  expect(result.current.value).toContain("Hanoi"); // Restore sharing only after the deliberate refresh.
  rerender({ account: 2 }); // Switch to another verified account.
  expect(result.current.value).toBeNull(); // Never retain the previous customer's location.
}); // End manual-location lifecycle coverage.

test.each([
  [1, "permission was denied"],
  [2, "could not determine"],
  [3, "timed out"],
])(
  "browser failure %s has an accurate explanation",
  (code: number, expected: string): void => {
    // Do not mislabel permission failures as API quotas.
    const getCurrentPosition = vi.fn(
      (_success: PositionCallback, failure: PositionErrorCallback): void =>
        failure({
          code,
          message: "Synthetic browser failure",
        } as GeolocationPositionError),
    ); // Simulate one device failure.
    vi.stubGlobal("navigator", { geolocation: { getCurrentPosition } }); // Keep tests independent of real device location.
    const { result } = renderHook(() => useAgentLocation(1)); // Start without a shared location.
    expect(getCurrentPosition).not.toHaveBeenCalled(); // Rendering must not request permission.
    act((): void => { void result.current.share(); }); // Request location explicitly.
    expect(result.current.error).toContain(expected);
    expect(result.current.value).toBeNull(); // Preserve a usable manual fallback.
  },
); // End browser error coverage.

test("coordinates include accuracy and ignore late permission callbacks after clearing", async (): Promise<void> => {
  // Preserve consent during asynchronous device requests.
  let success: PositionCallback | null = null; // Retain the simulated browser callback.
  const getCurrentPosition = vi.fn((callback: PositionCallback): void => {
    success = callback;
  }); // Keep permission pending until the test resolves it.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition } }); // Use no external location provider.
  const { result } = renderHook(() => useAgentLocation(1)); // Start a synthetic account session.
  act((): void => { void result.current.share(); }); // Begin one device request.
  const position: GeolocationPosition = {
    coords: { latitude: 21.0285, longitude: 105.8542, accuracy: 75 },
    timestamp: Date.now(),
  } as GeolocationPosition; // Reuse one minimal coordinate example.
  await act(async (): Promise<void> => {
    (success as unknown as PositionCallback)(position);
    await Promise.resolve();
  }); // Supply the device fix and resolve the synthetic address.
  expect(result.current.value).toContain("latitude 21.028500");
  expect(result.current.value).toContain("accuracy 75 metres"); // Keep the actual precision visible to the agent.
  expect(getCurrentPosition.mock.calls[0]?.[2]).toEqual({
    timeout: 10000,
    maximumAge: 60000,
    enableHighAccuracy: false,
  }); // Preserve the specified one-shot acquisition options.
  act((): void => { void result.current.share(); }); // Begin another request that will finish late.
  act((): void => result.current.clear()); // Revoke application sharing before the response arrives.
  act((): void => {
    (success as unknown as PositionCallback)(position);
  }); // Deliver the old callback afterward.
  expect(result.current.value).toBeNull(); // Clearing must remain authoritative.
}); // End late-callback coverage.

test.each([true, false])(
  "missing browser location has a distinct secure-context explanation: %s",
  (secure: boolean): void => {
    // Keep device support separate from permission and quota failures.
    vi.stubGlobal("isSecureContext", secure); // Exercise both secure and insecure pages.
    vi.stubGlobal("navigator", {}); // Simulate a browser without the device API.
    const { result } = renderHook(() => useAgentLocation(1)); // Render without requesting device access.
    act((): void => { void result.current.share(); }); // Explain the failure only after explicit consent.
    expect(result.current.error).toContain(
      secure ? "does not support" : "secure",
    ); // Preserve the reason that determines the user's next step.
    expect(result.current.value).toBeNull(); // Keep manual entry available.
  },
); // End support and security-context checks.

test("fresh location is reused and an expired fix refreshes once", async (): Promise<void> => { // Exercise preparation at submission time.
  vi.useFakeTimers(); // Advance expiry without waiting.
  const getCurrentPosition = vi.fn((success: PositionCallback): void => success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition)); // Return a new synthetic fix.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition } }); // Avoid real location access.
  const { result } = renderHook(() => useAgentLocation(1)); // Begin disabled.
  expect(await result.current.prepare()).toBeNull(); // Disabled submission never asks for location.
  await act(async (): Promise<void> => { await result.current.share(); }); // Enable sharing deliberately.
  expect(result.current.enabled).toBe(true); // Publish consent after success.
  expect(await result.current.prepare()).toContain("latitude 21.000000"); // Reuse a fresh fix.
  expect(getCurrentPosition).toHaveBeenCalledTimes(1); // Avoid unnecessary requests.
  act((): void => { vi.advanceTimersByTime(15 * 60 * 1000); }); // Expire the fix.
  await act(async (): Promise<void> => { await result.current.prepare(); }); // Refresh on submission only.
  expect(getCurrentPosition).toHaveBeenCalledTimes(2); // Acquire exactly one new position.
}); // End freshness coverage.

test("failed refresh omits location while cancellation releases an awaiting submission", async (): Promise<void> => { // Never block chat or restore stale consent.
  vi.useFakeTimers(); // Control expiry deterministically.
  let success!: PositionCallback; // Resolve acquisition deliberately.
  let failure!: PositionErrorCallback; // Resolve a refresh failure deliberately.
  const getCurrentPosition = vi.fn((ok: PositionCallback, fail: PositionErrorCallback): void => { success = ok; failure = fail; }); // Keep requests pending.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition } }); // Simulate the device.
  const { result } = renderHook(() => useAgentLocation(1)); // Start with sharing off.
  act((): void => { void result.current.share(); }); // Start initial opt-in.
  expect(result.current.enabled).toBe(false); // Pending permission is not an enabled preference.
  expect(result.current.sharing).toBe(true); // Show pending feedback.
  await act(async (): Promise<void> => { success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition); await Promise.resolve(); }); // Enable after device and address success.
  act((): void => { vi.advanceTimersByTime(15 * 60 * 1000); }); // Expire the fix.
  let prepared!: Promise<string | null>; // Observe one refresh.
  act((): void => { prepared = result.current.prepare(); }); // Wait before submission.
  act((): void => { failure({ code: 3 } as GeolocationPositionError); }); // Simulate timeout.
  expect(await prepared).toBeNull(); // Send without expired location.
  expect(result.current.enabled).toBe(true); // Retain opted-in intent after temporary timeout.
  act((): void => { prepared = result.current.prepare(); }); // Start a later deliberate refresh.
  act((): void => { result.current.clear(); }); // Disable while waiting.
  expect(await prepared).toBeNull(); // Release the draft's pending submission immediately.
  act((): void => { success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition); }); // Deliver the cancelled callback.
  expect(result.current.enabled).toBe(false); // Do not restore consent.
  expect(result.current.read()).toBeNull(); // Never send revoked coordinates.
}); // End failed-refresh and cancellation coverage.

test("browser permission revocation clears sharing and a pending request", async (): Promise<void> => { // Listen during acquisition as well as after success.
  const permission: EventTarget & { state: string } = Object.assign(new EventTarget(), { state: "prompt" }); // Simulate browser permission events.
  vi.stubGlobal("navigator", { permissions: { query: vi.fn().mockResolvedValue(permission) }, geolocation: { getCurrentPosition: vi.fn() } }); // Leave the device request pending.
  const { result } = renderHook(() => useAgentLocation(1)); // Mount the real observer.
  await act(async (): Promise<void> => { await Promise.resolve(); }); // Install the permission listener.
  act((): void => { void result.current.share(); }); // Start explicit sharing.
  act((): void => { permission.state = "denied"; permission.dispatchEvent(new Event("change")); }); // Revoke browser permission.
  expect(result.current.sharing).toBe(false); // Cancel pending feedback.
  expect(result.current.error).toContain("browser's site settings"); // Explain permission revocation.
  expect(result.current.enabled).toBe(false); // Revoke application consent too.
  expect(result.current.read()).toBeNull(); // Remove all current location context.
}); // End browser revocation coverage.

test("an account switch rejects a pending location callback", async (): Promise<void> => { // Keep opt-in bound to the original identity.
  let success!: PositionCallback; // Hold the old account's browser callback.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition: (callback: PositionCallback): void => { success = callback; } } }); // Simulate a delayed fix.
  const { result, rerender } = renderHook(({ account }: { account: number }) => useAgentLocation(account), { initialProps: { account: 1 } }); // Start the first account.
  let acquisition!: Promise<string | null>; // Observe cancellation on switching.
  act((): void => { acquisition = result.current.share(); }); // Opt in for account one.
  rerender({ account: 2 }); // Change verified identity while permission is pending.
  expect(await acquisition).toBeNull(); // Release the previous account's request.
  act((): void => { success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition); }); // Deliver the late fix.
  expect(result.current.enabled).toBe(false); // Do not inherit sharing.
  expect(result.current.read()).toBeNull(); // Do not inherit coordinates.
}); // End asynchronous account-isolation coverage.
