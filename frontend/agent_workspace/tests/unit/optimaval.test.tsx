import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"; // Exercise production review and appearance components.
import { afterEach, beforeEach, expect, test, vi } from "vitest"; // Isolate synthetic transport and browser state.
import type { ReactNode } from "react"; // Type the small theme consumer.
import { readInterrupts } from "../../../src/hooks/useAgentChat"; // Parse actual per-call interrupt containers.
import { ReviewCard } from "../../../src/pages/OptimavalPage"; // Keep review field validation in the real component.
import { ThemeProvider, useTheme } from "../../../src/context/ThemeContext"; // Verify site-wide appearance persistence.
import { request, sessionFetch, setAccessToken } from "../../../src/lib/api"; // Reuse the account-safe streaming and upload transport.
import type { ReviewAction } from "../../../src/types/optimaval"; // Keep synthetic approval data aligned with the contract.

beforeEach((): void => {
  sessionStorage.clear();
  localStorage.clear();
  setAccessToken(null);
  document.documentElement.dataset.theme = "light";
}); // Default every test to a fresh account and light appearance.
afterEach((): void => {
  cleanup();
  vi.unstubAllGlobals();
}); // Release mounted components and network substitutes.

const action: ReviewAction = {
  id: "checkpoint-interrupt",
  name: "request_customer_refund",
  args: { order_id: 123, description: "Damaged item" },
  description: "Review this action",
}; // Reuse one minimal refund example.

test("interrupt parsing preserves exact identifiers and rejects unsupported tools", (): void => {
  // Avoid position-based resume decisions.
  const interrupt = {
    id: action.id,
    value: { type: "tool_approval", name: action.name, args: action.args },
  }; // Match the installed per-call middleware.
  expect(
    readInterrupts([
      { interrupts: [interrupt] },
      { tasks: { first: [interrupt] } },
    ]),
  ).toEqual([
    { ...action, description: "Review this proposed refund action." },
  ]); // Deduplicate state and task copies.
  expect(
    readInterrupts({
      id: "other",
      value: { type: "tool_approval", name: "execute_sql", args: {} },
    }),
  ).toEqual([]); // Never expose arbitrary tool-edit controls.
}); // End interrupt contract check.

test("review edits keep declared fields and retain inputs after a failed resume", async (): Promise<void> => {
  // Preserve corrections on an uncertain network outcome.
  const resume = vi
    .fn()
    .mockRejectedValue(new Error("Recover the pending review.")); // Do not retry this write.
  render(<ReviewCard action={action} running={false} onReview={resume} />); // Use the production action card.
  fireEvent.click(screen.getByRole("button", { name: "Edit", exact: true })); // Open only the declared argument editor.
  fireEvent.change(screen.getByLabelText("Order ID"), {
    target: { value: "124" },
  }); // Edit the target record without identity fields.
  fireEvent.change(screen.getByLabelText("Description"), {
    target: { value: "Broken packaging" },
  }); // Preserve a useful explanation.
  fireEvent.click(
    screen.getByRole("button", { name: "Approve edited action" }),
  ); // Submit once to the native interrupt.
  await waitFor(() =>
    expect(resume).toHaveBeenCalledWith(
      action,
      "edit",
      { order_id: 124, description: "Broken packaging" },
      "",
    ),
  ); // Keep the tool name server-bound.
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Recover the pending review.",
  ); // Explain the failure inside the retained card.
  expect(
    (screen.getByLabelText("Description") as HTMLTextAreaElement).value,
  ).toBe("Broken packaging"); // Keep the user's edit available.
}); // End failed-review retention check.

test("a pending approval cannot be submitted twice", async (): Promise<void> => {
  // Guard the gap before React disables the button.
  let finish: () => void = (): void => undefined; // Hold the actual asynchronous boundary.
  const resume = vi.fn(
    (): Promise<void> =>
      new Promise((resolve): void => {
        finish = resolve;
      }),
  ); // Simulate one accepted pending resume.
  render(<ReviewCard action={action} running={false} onReview={resume} />); // Keep component behavior unchanged.
  const approve = screen.getByRole("button", { name: "Approve", exact: true }); // Select the normal approval action.
  fireEvent.click(approve);
  fireEvent.click(approve); // Simulate a rapid double click.
  expect(resume).toHaveBeenCalledOnce();
  finish(); // Release only the accepted decision.
  await waitFor(() =>
    expect((approve as HTMLButtonElement).disabled).toBe(false),
  ); // Restore controls after a settled callback.
}); // End duplicate-click check.

test("theme is shared and saved as one explicit preference", async (): Promise<void> => {
  // Keep appearance independent of account data.
  function Switch(): ReactNode {
    const { theme, toggleTheme } = useTheme();
    return <button onClick={toggleTheme}>{theme}</button>;
  } // Use one minimal real context consumer.
  const view = render(
    <ThemeProvider>
      <Switch />
    </ThemeProvider>,
  ); // Start with the pre-render light theme.
  fireEvent.click(screen.getByRole("button", { name: "light" })); // Select dark appearance.
  await waitFor(() =>
    expect(document.documentElement.dataset.theme).toBe("dark"),
  ); // Apply the entire site's theme variable scope.
  expect(localStorage.getItem("cd_theme_v1")).toBe("dark");
  view.unmount(); // Persist only the non-sensitive setting.
  render(
    <ThemeProvider>
      <Switch />
    </ThemeProvider>,
  );
  expect(screen.getByRole("button", { name: "dark" })).toBeTruthy(); // Reuse the bootstrap choice after remount.
}); // End appearance check.

test("document uploads preserve multipart boundaries and bearer authentication", async (): Promise<void> => {
  // Let the browser encode the selected file safely.
  const fetcher = vi
    .fn()
    .mockResolvedValue(new Response("{}", { status: 201 })); // Replace only network transport.
  vi.stubGlobal("fetch", fetcher);
  setAccessToken("synthetic-seller"); // Use a synthetic tab credential.
  const body: FormData = new FormData();
  body.append("file", new File(["Policy"], "policy.txt"));
  body.append("visibility", "private"); // Keep the owner out of form data.
  await request("/api/optimaval/documents", { method: "POST", body }); // Execute the production transport.
  expect(fetcher.mock.calls[0][1].body).toBe(body);
  expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty("Content-Type"); // Preserve automatic multipart boundary generation.
  expect(fetcher.mock.calls[0][1].headers.Authorization).toBe(
    "Bearer synthetic-seller",
  ); // Reuse the verified login identity.
}); // End upload transport check.

test("a native stream handshake from a previous account is discarded", async (): Promise<void> => {
  // Protect SDK operations as well as ordinary fetch calls.
  let finish: (response: Response) => void = (): void => undefined; // Hold the response handshake.
  vi.stubGlobal(
    "fetch",
    vi.fn(
      (): Promise<Response> =>
        new Promise((resolve): void => {
          finish = resolve;
        }),
    ),
  ); // Delay the actual transport boundary.
  setAccessToken("first-account");
  const pending: Promise<Response> = sessionFetch(
    "http://127.0.0.1:2024/threads",
  ); // Start in the first session.
  setAccessToken("second-account");
  finish(new Response("{}", { status: 200 })); // Complete after switching identity.
  await expect(pending).rejects.toMatchObject({ name: "AbortError" }); // Prevent old private data from reaching the new account.
}); // End stream account-isolation check.
