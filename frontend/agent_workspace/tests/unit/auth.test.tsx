import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"; // Exercise the actual form component.
import { afterEach, expect, test, vi } from "vitest"; // Keep component checks isolated.
import { MemoryRouter } from "react-router-dom"; // Provide existing navigation behavior.
import { AuthModal } from "../../../src/components/AuthModal"; // Keep the real UI and its action hook.
import { useStore } from "../../../src/context/StoreContext"; // Substitute only the provider boundary.

vi.mock("../../../src/context/StoreContext", (): object => ({ useStore: vi.fn() })); // Avoid database or network dependencies in this component check.
afterEach((): void => cleanup()); // Remove dialogs between tests.

test("login sends the entered password and keeps a failed form open", async (): Promise<void> => { // Verify the former passwordless mock was removed.
  const login = vi.fn().mockRejectedValue(new Error("Invalid email or password.")); // Simulate an expected service failure.
  const close = vi.fn(); // Observe whether the dialog closes too early.
  vi.mocked(useStore).mockReturnValue({ isAuthModalOpen: true, closeAuthModal: close, login, register: vi.fn() } as unknown as ReturnType<typeof useStore>); // Supply the narrow component dependency.
  render(<MemoryRouter><AuthModal /></MemoryRouter>); // Render the production dialog.
  fireEvent.change(screen.getByPlaceholderText("customer@commondays.vn"), { target: { value: "test@example.com" } }); // Enter a real email field.
  fireEvent.change(screen.getByPlaceholderText("Enter your password"), { target: { value: "EnteredPassword42!" } }); // Enter a synthetic test password.
  fireEvent.click(screen.getByRole("button", { name: "LOG IN", exact: true })); // Submit using the visible action.
  await waitFor(() => expect(login).toHaveBeenCalledWith("test@example.com", "EnteredPassword42!", "customer")); // Forward the password and selected portal.
  expect(await screen.findByRole("alert")).toBeTruthy(); // Require a visible failure region.
  expect(screen.getByRole("alert").textContent).toContain("Invalid email or password."); // Show the safe service error.
  expect(close).not.toHaveBeenCalled(); // Preserve the open form.
  expect((screen.getByPlaceholderText("customer@commondays.vn") as HTMLInputElement).value).toBe("test@example.com"); // Preserve entered values for correction.
}); // End failed-login behavior.
