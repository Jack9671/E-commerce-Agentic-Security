import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"; // Exercise the real shared session boundary.
import { afterEach, expect, test, vi } from "vitest"; // Replace only authentication and the native transport.
import { MemoryRouter, useLocation } from "react-router-dom"; // Preserve the same deep link while authentication restores.
import type { ReactNode } from "react"; // Type the minimal presentation probe.
import {
  OptimavalProvider,
  useOptimaval,
} from "../../../src/context/OptimavalContext"; // Test the production session owner.

const store = vi.hoisted(() => ({
  account: null as { account_id: number } | null,
})); // Model verified account restoration without network requests.
vi.mock("../../../src/context/StoreContext", () => ({ useStore: () => store })); // Keep account changes under the test's control.
vi.mock("../../../src/components/OptimavalController", () => ({
  default: (): null => null,
})); // Avoid graph execution in a session ownership test.

afterEach((): void => {
  cleanup();
  store.account = null;
}); // Release location timers and synthetic identities.

function Probe(): ReactNode {
  // Expose the smallest observable session state.
  const session = useOptimaval(); // Read the real context instead of duplicating its implementation.
  const route = useLocation(); // Inspect navigation after an actual account change.
  return (
    <>
      <output aria-label="Selection">{session.threadId || "new"}</output>
      <output aria-label="Path">{route.pathname}</output>
      <output aria-label="Images">{session.images.length}</output>
      <button onClick={(): void => session.select("another-thread")}>Select another conversation</button>
      <output aria-label="Draft">{session.draft || "empty"}</output>
      <output aria-label="Location">{session.location.value || "none"}</output>
      <button
        onClick={(): void => {
          session.setDraft("My question");
          session.setImages([{id: "one", name: "red.png", url: "data:image/png;base64,synthetic"}]);
          session.location.setManual("Hanoi");
        }}
      >
        Prepare draft
      </button>
    </>
  ); // Reuse one minimal private draft and place.
} // End observable session consumer.

function Surface(): ReactNode {
  // Keep the same mounted provider during account restoration.
  return (
    <MemoryRouter initialEntries={["/optimaval/chat/saved-thread"]}>
      <OptimavalProvider>
        <Probe />
      </OptimavalProvider>
    </MemoryRouter>
  ); // Start with a saved conversation URL.
} // End test surface.

test("a verified saved login preserves the requested conversation link", async (): Promise<void> => {
  // Cover a hard reload of an owned conversation.
  const view = render(<Surface />); // Initially the account is still being restored.
  store.account = { account_id: 1 }; // Complete the existing authentication check.
  view.rerender(<Surface />); // Preserve the mounted router and provider.
  await waitFor(() =>
    expect(screen.getByLabelText("Selection").textContent).toBe("saved-thread"),
  ); // Restore the requested conversation instead of creating an empty chat.
  expect(screen.getByLabelText("Path").textContent).toBe(
    "/optimaval/chat/saved-thread",
  ); // Keep a stable deep link.
}); // End restored-login regression.

test("switching accounts clears the previous conversation draft and location", async (): Promise<void> => {
  // Enforce the same privacy boundary for both chat surfaces.
  store.account = { account_id: 1 }; // Start with an already verified account.
  const view = render(<Surface />); // Restore the first account's saved thread.
  fireEvent.click(screen.getByRole("button", { name: "Prepare draft" })); // Retain one private draft and one manually shared place.
  expect(screen.getByLabelText("Draft").textContent).toBe("My question"); // Establish the private state before switching.
  store.account = { account_id: 2 }; // Verify a different account.
  view.rerender(<Surface />); // Keep the application shell mounted.
  await waitFor(() =>
    expect(screen.getByLabelText("Path").textContent).toBe("/optimaval/chat"),
  ); // Remove the previous account's conversation URL.
  expect(screen.getByLabelText("Selection").textContent).toBe("new"); // Do not select another account's thread.
  expect(screen.getByLabelText("Images").textContent).toBe("0"); // Drop private image drafts too.
  expect(screen.getByLabelText("Draft").textContent).toBe("empty"); // Clear its unsent text.
  expect(screen.getByLabelText("Location").textContent).toBe("none"); // Clear its location as well.
}); // End account-change regression.


test("explicit conversation changes clear image drafts", (): void => { // Keep account-scoped drafts bound to their conversation.
  store.account = { account_id: 1 }; // Start a synthetic authenticated session.
  render(<Surface />); // Use the production provider.
  fireEvent.click(screen.getByRole("button", { name: "Prepare draft" })); // Attach one synthetic draft.
  expect(screen.getByLabelText("Images").textContent).toBe("1"); // Establish private state.
  fireEvent.click(screen.getByRole("button", { name: "Select another conversation" })); // Change selection deliberately.
  expect(screen.getByLabelText("Images").textContent).toBe("0"); // Clear previous attachments.
}); // End selection cleanup.
