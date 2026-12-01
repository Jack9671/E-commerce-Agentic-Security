import { act, cleanup, render, screen } from "@testing-library/react"; // Exercise the actual Settings surface.
import userEvent from "@testing-library/user-event"; // Use native keyboard activation.
import { afterEach, expect, test, vi } from "vitest"; // Keep browser and account fixtures isolated.
import { MemoryRouter } from "react-router-dom"; // Provide the same account-scoped routing boundary.
import { OptimavalProvider } from "../../../src/context/OptimavalContext"; // Reuse the real location owner.
import { SettingsPage } from "../../../src/pages/SettingsPage"; // Test the implemented switch and messages.
vi.mock("../../../src/lib/location", () => ({ reverseLocation: vi.fn().mockResolvedValue({ address: "Hoàn Kiếm, Hanoi, Vietnam", result_type: "district", distance_metres: 12 }) })); // Keep unit tests independent of provider quota.
const store = vi.hoisted(() => ({ account: { account_id: 1 } as { account_id: number } | null, openAuthModal: vi.fn() })); // Use a synthetic verified account.
vi.mock("../../../src/context/StoreContext", () => ({ useStore: () => store })); // Avoid network authentication in a component check.
afterEach((): void => { cleanup(); vi.unstubAllGlobals(); store.account = { account_id: 1 }; store.openAuthModal.mockClear(); }); // Release session state.

test("Settings keyboard switch shows pending, cancels late fixes, and enables only after success", async (): Promise<void> => { // Cover the user-visible asynchronous states.
  vi.stubGlobal("isSecureContext", true); // Simulate local HTTPS-equivalent access.
  let success!: PositionCallback; // Hold the synthetic permission response.
  vi.stubGlobal("navigator", { geolocation: { getCurrentPosition: (callback: PositionCallback): void => { success = callback; } } }); // Start pending without a native prompt.
  render(<MemoryRouter initialEntries={["/settings"]}><OptimavalProvider><SettingsPage /></OptimavalProvider></MemoryRouter>); // Mount the actual session owner.
  const user = userEvent.setup(); // Exercise keyboard and pointer behavior.
  const toggle = screen.getByRole("switch", { name: "Share Location With Optimaval" }); // Require an accessible label.
  toggle.focus(); // Reach the switch through focus.
  await user.keyboard(" "); // Activate with Space.
  expect(screen.getByRole("status").textContent).toBe("Requesting Location…"); // Explain permission acquisition.
  expect(toggle.getAttribute("aria-checked")).toBe("false"); // Do not claim sharing before success.
  await user.keyboard(" "); // Cancel with the same accessible control.
  act((): void => { success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition); }); // Deliver an obsolete callback.
  expect(toggle.getAttribute("aria-checked")).toBe("false"); // Remain disabled after cancellation.
  await user.click(toggle); // Opt in again deliberately.
  await act(async (): Promise<void> => { success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition); await Promise.resolve(); }); // Complete the current request and address lookup.
  expect(toggle.getAttribute("aria-checked")).toBe("true"); // Enable only after success.
  await user.click(toggle); // Turn sharing off.
  expect(screen.getByRole("status").textContent).toContain("not shared"); // Confirm immediate revocation.
}); // End keyboard and pending-state coverage.

test("Settings guest view offers the shared login dialog", async (): Promise<void> => { // Protect direct access.
  store.account = null; // Start unauthenticated.
  render(<MemoryRouter initialEntries={["/settings"]}><OptimavalProvider><SettingsPage /></OptimavalProvider></MemoryRouter>); // Keep the destination available.
  expect(screen.queryByRole("switch")).toBeNull(); // Hide private preferences.
  await userEvent.click(screen.getByRole("button", { name: "Log In" })); // Request authentication.
  expect(store.openAuthModal).toHaveBeenCalledWith({ tab: "login" }); // Reuse the existing account dialog.
}); // End guest protection coverage.
