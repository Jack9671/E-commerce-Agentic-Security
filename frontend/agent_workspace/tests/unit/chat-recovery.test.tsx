import { act, cleanup, renderHook, waitFor } from "@testing-library/react"; // Exercise recovery through the actual chat controller.
import { afterEach, beforeEach, expect, test, vi } from "vitest"; // Replace only native transport and account lookup.
import { useAgentChat } from "../../../src/hooks/useAgentChat"; // Verify the production checkpoint selection logic.
import { setAccessToken } from "../../../src/lib/api"; // Keep the synthetic session identity stable.
import type { DisplayMessage } from "../../../src/types/optimaval"; // Type saved tool presentation fixtures.

const native = vi.hoisted(() => ({
  threads: { search: vi.fn(), get: vi.fn(), getState: vi.fn() },
  runs: { list: vi.fn(), stream: vi.fn() },
})); // Model only the read-only calls used by recovery.
const store = vi.hoisted(() => ({
  account: { account_id: 1 },
  refresh: vi.fn(async (): Promise<void> => undefined),
})); // Avoid account changes during a checkpoint read.
vi.mock("../../../src/lib/optimaval", () => ({ agentClient: () => native })); // Keep every request inside the deterministic fixture.
vi.mock("../../../src/context/StoreContext", () => ({ useStore: () => store })); // Preserve the controller's public store boundary.
const interrupt = {
  id: "saved-review",
  value: {
    type: "tool_approval",
    name: "request_customer_refund",
    args: { order_id: 123, description: "Damaged item" },
  },
}; // Reuse one minimal persisted approval.

const duplicateHistory: DisplayMessage[] = [ // Model old immediate and later saved copies of one result.
  { id: "call_one", role: "tool", tool_call_id: "call_one", name: "search_database", content: "" }, // Capture the result before native ID assignment.
  { id: "framework_uuid", role: "tool", tool_call_id: "call_one", name: "search_database", content: "" }, // Capture the same result after native ID assignment.
]; // Keep the fixture synthetic.

beforeEach((): void => {
  // Model a thread metadata read that lags behind its checkpoint.
  setAccessToken(null); // Use a stable synthetic identity without actual network authentication.
  native.threads.search.mockResolvedValue([]); // Keep sidebar reads independent of the selected checkpoint.
  native.threads.get.mockResolvedValue({
    thread_id: "saved-thread",
    metadata: { security_mode: "secure" },
    status: "interrupted",
    interrupts: { old_task: [interrupt] },
  }); // Retain the previous native summary deliberately.
  native.runs.list.mockResolvedValue([]); // Confirm that no accepted work remains active.
}); // End recovery setup.
afterEach((): void => {
  cleanup();
  setAccessToken(null);
}); // Release the controller and its synthetic identity.

test("completed checkpoint tasks override an older thread review summary", async (): Promise<void> => {
  // Prevent completed approvals from reappearing after recovery.
  native.threads.getState.mockResolvedValue({
    values: { display_history: [] },
    tasks: [],
  }); // The latest checkpoint has finished the reviewed action.
  const { result } = renderHook(() => useAgentChat("saved-thread")); // Restore the selected conversation through production logic.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Wait for the complete native read sequence.
  expect(result.current.interrupts).toEqual([]); // Never merge a stale thread summary back into current task state.
  expect(result.current.running).toBe(false); // Keep the composer and row actions available after completion.
}); // End stale-summary regression.

test("a pending checkpoint task keeps its exact approval identifier", async (): Promise<void> => {
  // Preserve mandatory review while fixing stale completed reviews.
  native.threads.getState.mockResolvedValue({
    values: { display_history: [] },
    tasks: [{ id: "task", interrupts: [interrupt] }],
  }); // Return the actual checkpoint-owned approval.
  const { result } = renderHook(() => useAgentChat("saved-thread")); // Restore the same minimal conversation.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Wait for authoritative state restoration.
  expect(result.current.interrupts.map((action): string => action.id)).toEqual([
    "saved-review",
  ]); // Keep the exact resume key instead of dropping an unfinished action.
}); // End pending-review protection.

test("saved duplicate tool results display once on recovery", async (): Promise<void> => { // Repair old conversations on read without rewriting stored checkpoints.
  native.threads.getState.mockResolvedValue({ values: { display_history: duplicateHistory }, tasks: [] }); // Return an old duplicated snapshot.
  const { result } = renderHook(() => useAgentChat("saved-thread")); // Use the actual recovery path.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Wait for authoritative restoration.
  expect(result.current.history).toHaveLength(1); // Show one completion card.
  expect(result.current.history[0]?.id).toBe("tool:call_one"); // Match the corrected backend identity.
}); // End saved history regression.

test("streamed duplicate tool results display once before final recovery", async (): Promise<void> => { // Cover active streams separately from saved history.
  native.threads.getState.mockResolvedValue({ values: { display_history: [] }, tasks: [] }); // Start with a clean conversation.
  let finish!: () => void; // Hold the stream open after its values event.
  const pending: Promise<void> = new Promise((resolve): void => { finish = resolve; }); // Observe live state before final reload.
  native.runs.stream.mockImplementation(async function* (): AsyncGenerator<unknown> { // Replace only native transport.
    yield { event: "values", data: { display_history: duplicateHistory } }; // Simulate an older server snapshot.
    await pending; // Keep final recovery from hiding a stream-only regression.
  }); // End deterministic stream.
  const { result } = renderHook(() => useAgentChat("saved-thread")); // Use the production stream consumer.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Finish initial restoration.
  let submitted!: Promise<boolean>; // Own the single pending submission.
  act((): void => { submitted = result.current.send("Find an item", "secure", "off"); }); // Send exactly once.
  await waitFor(() => expect(result.current.history).toHaveLength(1)); // Normalize the live snapshot immediately.
  expect(result.current.history[0]?.id).toBe("tool:call_one"); // Preserve the tool-call identity.
  await act(async (): Promise<void> => { finish(); await submitted; }); // Finish and release the stream.
}); // End live history regression.

test("location preparation keeps the draft submission single and respects revocation", async (): Promise<void> => { // Guard the async location gap before native execution.
  native.threads.getState.mockResolvedValue({ values: { display_history: [] }, tasks: [] }); // Restore an ordinary conversation.
  native.runs.stream.mockImplementation(async function* (): AsyncGenerator<never> { return; }); // Accept one deterministic stream.
  let finish!: (value: string | null) => void; // Hold location preparation pending.
  const prepare = vi.fn((): Promise<string | null> => new Promise((resolve): void => { finish = resolve; })); // Simulate an expired fix refresh.
  const read = vi.fn((): string | null => null); // Sharing was turned off after the fix was requested.
  const { result } = renderHook(() => useAgentChat("saved-thread", undefined, "old coordinates", prepare, read)); // Use the production transport guard.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Finish checkpoint restoration first.
  let submitted!: Promise<boolean>; // Keep the first message pending.
  act((): void => { submitted = result.current.send("My draft", "secure", "off"); }); // Start one deliberate submission.
  expect(native.runs.stream).not.toHaveBeenCalled(); // Wait for location before sending.
  expect(await result.current.send("My draft", "secure", "off")).toBe(false); // Reject a duplicate during the wait.
  await act(async (): Promise<void> => { finish("fresh coordinates"); await submitted; }); // Resume only the original submission.
  expect(prepare).toHaveBeenCalledTimes(1); // Acquire location once.
  expect(native.runs.stream).toHaveBeenCalledTimes(1); // Submit exactly one native run.
  expect(native.runs.stream.mock.calls[0]?.[2].context.current_location_address).toBeNull(); // Recheck revoked consent before transmission.
}); // End asynchronous submission regression.


test("image-only prompts send exactly one native multimodal run", async (): Promise<void> => { // Cover the formerly rejected empty-text case.
  native.runs.stream.mockClear(); // Isolate this submission's transport calls.
  native.threads.getState.mockResolvedValue({ values: { display_history: [] }, tasks: [] }); // Restore an ordinary conversation.
  native.runs.stream.mockImplementation(async function* (): AsyncGenerator<never> { return; }); // Complete deterministic streaming.
  const { result } = renderHook(() => useAgentChat("saved-thread")); // Use the real submission guard.
  await waitFor(() => expect(result.current.loading).toBe(false)); // Wait for checkpoint restoration.
  await act(async (): Promise<void> => { await result.current.send("", "secure", "off", [{id:"one",name:"red.png",url:"data:image/png;base64,synthetic"}]); }); // Submit one image without text.
  expect(native.runs.stream).toHaveBeenCalledTimes(1); // Do not duplicate an image run.
  expect(native.runs.stream.mock.calls[0]?.[2].input.messages[0].content).toEqual([{type:"image_url",image_url:{url:"data:image/png;base64,synthetic"}}]); // Preserve native blocks.
}); // End image-only submission regression.
