import { useRef, useState } from "react"; // Share pending and failure behavior across existing forms.

type Result<T> = { ok: true; value: T } | { ok: false }; // Close dialogs only after confirmed success.
export function useAction(): { busy: boolean; error: string; run: <T>(action: () => Promise<T>) => Promise<Result<T>>; clear: () => void } { // Keep action handlers readable.
  const [busy, setBusy] = useState(false); // Disable repeated submissions.
  const [error, setError] = useState(""); // Display a safe service message.
  const running = useRef(false); // Guard clicks before React commits the busy render.
  async function run<T>(action: () => Promise<T>): Promise<Result<T>> { // Execute once without automatic retry.
    if (running.current) return { ok: false }; // Ignore repeated clicks.
    running.current = true; setBusy(true); setError(""); // Preserve current form values while waiting.
    try { return { ok: true, value: await action() }; } // Return confirmed service success.
    catch (failure: unknown) { if (!(failure instanceof DOMException && failure.name === "AbortError")) setError(failure instanceof Error ? failure.message : "The request failed."); return { ok: false }; } // Ignore stale account responses.
    finally { running.current = false; setBusy(false); } // Release the pending guard on every exit.
  } // End action execution.
  return { busy, error, run, clear: (): void => setError("") }; // Let opening a new form clear an earlier error.
} // End shared hook.
