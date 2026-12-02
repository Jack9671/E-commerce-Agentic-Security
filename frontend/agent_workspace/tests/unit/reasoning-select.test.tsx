import { fireEvent, render, screen, cleanup } from "@testing-library/react"; // Exercise actual component events without a backend.
import { afterEach, expect, test, vi } from "vitest"; // Keep selection and form submission assertions isolated.
import { ReasoningSelect } from "../../../src/components/ReasoningSelect"; // Test the shared full/compact presentation.

afterEach(cleanup); // Release document listeners and mounted controls.

test("heading appears only on open and pointer selection commits once", (): void => { // Preserve the user's requested closed caption.
  const change = vi.fn(); // Observe actual preference changes.
  render(<ReasoningSelect value="high" disabled={false} onChange={change} />); // Start at a nondefault level.
  const control = screen.getByRole("combobox", { name: "Reasoning" }); // Use the accessible control name.
  expect(control.textContent).toBe("High⌄"); // Show the selected mode rather than the heading.
  expect(screen.queryByText("Reasoning")).toBeNull(); // Hide the visual heading while closed.
  fireEvent.click(control); // Open the DOM menu.
  expect(screen.getByRole("listbox", { name: "Reasoning" })).toBeTruthy(); // Label the options through the visible heading.
  expect(screen.getAllByRole("option").map((option): string | null => option.textContent)).toEqual(["Off", "Low", "High", "Max"]); // Keep all modes.
  fireEvent.click(screen.getByRole("option", { name: "Low" })); // Choose with a pointer.
  expect(change).toHaveBeenCalledExactlyOnceWith("low"); // Avoid duplicate updates.
  expect(screen.queryByRole("listbox")).toBeNull(); // Close after selection.
}); // End pointer behavior.

test("keyboard exploration cancels or commits without submitting the chat", (): void => { // Keep Enter local to the menu.
  const change = vi.fn(); const submit = vi.fn((event: React.FormEvent): void => event.preventDefault()); // Observe both independent events.
  const parentKey = vi.fn(); // Compact chat must not receive Escape from its open menu.
  render(<form onSubmit={submit} onKeyDown={parentKey}><ReasoningSelect value="high" disabled={false} onChange={change} /></form>); // Match the real composer context.
  const control = screen.getByRole("combobox"); // Retain focus on the control.
  fireEvent.keyDown(control, { key: "ArrowUp" }); // Highlight Low without changing the preference.
  expect(change).not.toHaveBeenCalled(); // Do not commit navigation alone.
  parentKey.mockClear(); // Observe only the dismissal event next.
  fireEvent.keyDown(control, { key: "Escape" }); // Cancel the exploratory selection.
  expect(parentKey).not.toHaveBeenCalled(); // Keep the surrounding compact chat open.
  expect(screen.queryByRole("listbox")).toBeNull(); // Close on Escape.
  fireEvent.keyDown(control, { key: "Enter" }); // Reopen at High.
  fireEvent.keyDown(control, { key: "Home" }); // Move to Off.
  fireEvent.keyDown(control, { key: "Enter" }); // Confirm once.
  expect(change).toHaveBeenCalledExactlyOnceWith("off"); // Use the canonical backend value.
  expect(submit).not.toHaveBeenCalled(); // Never submit the draft through a reasoning action.
}); // End keyboard behavior.

test("outside click, blur, and disabled state dismiss the popup", (): void => { // Avoid floating menus after leaving the control.
  const change = vi.fn(); // No dismiss action should update a setting.
  const view = render(<ReasoningSelect value="low" disabled={false} onChange={change} />); // Start with an enabled selector.
  const control = screen.getByRole("combobox"); // Target the shared trigger.
  fireEvent.click(control); fireEvent.pointerDown(document.body); // Dismiss using the page background.
  expect(screen.queryByRole("listbox")).toBeNull(); // Close outside the wrapper.
  fireEvent.click(control); fireEvent.blur(control, { relatedTarget: document.body }); // Dismiss by keyboard focus transfer.
  expect(screen.queryByRole("listbox")).toBeNull(); // Close when tabbing away.
  fireEvent.click(control); view.rerender(<ReasoningSelect value="low" disabled={true} onChange={change} />); // Simulate a locked run.
  expect(screen.queryByRole("listbox")).toBeNull(); // Remove stale choices during a run.
  expect((control as HTMLButtonElement).disabled).toBe(true); // Preserve existing edit restrictions.
  expect(change).not.toHaveBeenCalled(); // Dismissal is not selection.
}); // End dismissal and locking checks.
