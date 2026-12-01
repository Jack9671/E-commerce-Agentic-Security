import type { DisplayMessage } from "../types/optimaval"; // Normalize presentation records without changing native messages.

export function normalizeDisplayHistory(history: DisplayMessage[]): DisplayMessage[] { // Read old checkpoints and current streamed snapshots consistently.
  const records = new Map<string, DisplayMessage>(); // Preserve each logical message's first position.
  for (const message of history) { // Keep the latest result when the same tool call appears again.
    const id: string = message.role === "tool" && message.tool_call_id ? `tool:${message.tool_call_id}` : message.id; // Never merge separate executions merely because their tool names match.
    records.set(id, id === message.id ? message : { ...message, id }); // Leave the server snapshot untouched.
  } // Finish stable identity normalization.
  return [...records.values()]; // Render one completion per tool call.
} // End checkpoint compatibility normalization.
