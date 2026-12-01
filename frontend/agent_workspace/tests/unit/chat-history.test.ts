import { expect, test } from "vitest"; // Verify checkpoint compatibility without network calls.
import { normalizeDisplayHistory } from "../../../src/lib/chatHistory"; // Use the actual stream/recovery normalizer.
import type { DisplayMessage } from "../../../src/types/optimaval"; // Keep fixtures on the public presentation contract.

test("old tool duplicates collapse while real repeated executions remain", (): void => { // Reproduce the screenshot's saved history.
  const user: DisplayMessage = { id: "user", role: "user", content: "Find an item" }; // Preserve ordinary messages.
  const first: DisplayMessage = { id: "call_one", role: "tool", tool_call_id: "call_one", name: "search_database", content: "", status: "success" }; // Model the early result.
  const final: DisplayMessage = { ...first, id: "framework_uuid", status: "error", decision: "deny", content: "Final result" }; // Model the later authoritative copy.
  const repeated: DisplayMessage = { ...first, id: "other_uuid", tool_call_id: "call_two" }; // Keep a genuine second execution of the same tool.
  const history: DisplayMessage[] = normalizeDisplayHistory([user, first, final, repeated]); // Read an existing checkpoint.
  expect(history.map((message): string => message.id)).toEqual(["user", "tool:call_one", "tool:call_two"]); // Render one result per call.
  expect(history[1]).toMatchObject({ status: "error", decision: "deny", content: "Final result" }); // Preserve final action status and details.
  expect(first.id).toBe("call_one"); // Do not mutate server records.
  expect(normalizeDisplayHistory(history)).toEqual(history); // Replayed snapshots remain stable.
}); // End historical duplicate regression.

test("legacy results without call IDs retain their original identity", (): void => { // Preserve text-only older histories.
  const legacy: DisplayMessage = { id: "legacy", role: "tool", name: "search_database", content: "" }; // Keep missing metadata supported.
  expect(normalizeDisplayHistory([legacy])).toEqual([legacy]); // Avoid hiding an unrelated legacy result.
}); // End legacy fallback regression.
