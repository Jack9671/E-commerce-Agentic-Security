import { cleanup, fireEvent, render, screen } from "@testing-library/react"; // Exercise the actual accessible divider handlers.
import { afterEach, expect, test } from "vitest"; // Keep non-private preferences independent between checks.
import type { ReactNode } from "react"; // Type the smallest divider presentation.
import { useResizableWidth } from "../../../src/hooks/useResizableWidth"; // Test the shared production resizing behavior.

const key: string = "test_conversation_width"; // Store only this synthetic layout preference.
afterEach((): void => {
  cleanup();
  localStorage.removeItem(key);
}); // Release mounted listeners and saved dimensions.

function Divider({ maximum = 420 }: { maximum?: number }): ReactNode {
  // Reuse the full-page conversation width example.
  const resize = useResizableWidth(key, 258, 200, maximum); // Preserve the approved default and lower bound.
  return <div {...resize.separator} aria-label="Conversation width" />; // Observe its public accessibility contract.
} // End minimal test presentation.

test("keyboard sizing respects bounds and survives remounting", (): void => {
  // Verify the saved preference through the rendered control.
  const view = render(<Divider />); // Start with the approved default width.
  const divider = screen.getByRole("separator", { name: "Conversation width" }); // Use the same keyboard target as the application.
  expect(divider.getAttribute("aria-valuenow")).toBe("258"); // Keep the default stable.
  fireEvent.keyDown(divider, { key: "ArrowRight" }); // Enlarge the left conversation column.
  expect(divider.getAttribute("aria-valuenow")).toBe("274"); // Apply one precise keyboard step.
  view.unmount(); // Model leaving and reopening the workspace.
  render(<Divider />); // Restore the preference from non-private storage.
  const restored = screen.getByRole("separator", {
    name: "Conversation width",
  }); // Observe the newly mounted divider.
  expect(restored.getAttribute("aria-valuenow")).toBe("274"); // Persist an explicitly chosen width.
  fireEvent.keyDown(restored, { key: "Home" }); // Select the minimum width.
  expect(restored.getAttribute("aria-valuenow")).toBe("200"); // Preserve the lower bound.
  fireEvent.keyDown(restored, { key: "End" }); // Select the maximum width.
  expect(restored.getAttribute("aria-valuenow")).toBe("420"); // Preserve the upper bound.
  fireEvent.keyDown(restored, { key: "ArrowLeft", shiftKey: true }); // Allow a larger deliberate keyboard step.
  expect(restored.getAttribute("aria-valuenow")).toBe("380"); // Keep coarse sizing available without a pointer.
}); // End keyboard and persistence coverage.

test("a narrow viewport clamps presentation without losing the desktop preference", (): void => {
  // Reuse the same preference when available space changes.
  localStorage.setItem(key, "420"); // Simulate an existing desktop layout choice.
  const view = render(<Divider maximum={300} />); // Retain room for chat in a narrower container.
  const divider = screen.getByRole("separator", { name: "Conversation width" }); // Observe the current visible width.
  expect(divider.getAttribute("aria-valuenow")).toBe("300"); // Clamp only to the available space.
  expect(localStorage.getItem(key)).toBe("420"); // Preserve the user's wider desktop preference.
  view.rerender(<Divider maximum={420} />); // Return to a wide viewport.
  expect(divider.getAttribute("aria-valuenow")).toBe("420"); // Restore the intended width automatically.
}); // End viewport clamping coverage.

test("a malformed saved width restores a usable default", (): void => {
  // Reject invalid browser-storage values.
  localStorage.setItem(key, "invalid-width"); // Simulate stale or manually edited preferences.
  render(<Divider />); // Render the real hook without a valid saved number.
  expect(
    screen
      .getByRole("separator", { name: "Conversation width" })
      .getAttribute("aria-valuenow"),
  ).toBe("258"); // Keep a finite accessible control and the approved default.
}); // End malformed-preference coverage.
