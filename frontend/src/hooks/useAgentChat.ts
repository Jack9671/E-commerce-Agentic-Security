import { imageContent, type ChatImage } from "../lib/chatImages"; // Preserve native multimodal message blocks.
import { normalizeDisplayHistory } from "../lib/chatHistory"; // Hide duplicate tool results in older saved histories and live snapshots.
import { useCallback, useEffect, useMemo, useRef, useState } from "react"; // Keep owned conversation state independent of storefront records.
import type { Thread, ThreadState } from "@langchain/langgraph-sdk"; // Use native durable thread contracts.
// Routing is controlled by the shared Optimaval session. // Preserve conversation identity in the URL.
import { agentClient } from "../lib/optimaval"; // Share authenticated native transports.
import { accessToken } from "../lib/api"; // Ignore events from an older login.
import { useStore } from "../context/StoreContext"; // Refresh affected commerce data after completed agent actions.
import type {
  AgentState,
  Diagnostics,
  DisplayMessage,
  ReviewAction,
  SecurityMode,
  ThinkingMode,
} from "../types/optimaval"; // Keep all public presentation fields typed.

const GRAPHS: Record<SecurityMode, string> = {
  secure: "agent_with_security_control",
}; // Match backend graph registrations.
type Conversation = Thread<AgentState>; // Preserve native metadata and status fields.
type StreamEvent = { event: string; data: unknown; id?: string }; // Normalize legacy streaming events.

export function readInterrupts(input: unknown): ReviewAction[] {
  // Convert durable native per-call interrupts into review cards.
  const found = new Map<string, ReviewAction>(); // Deduplicate state and task copies by interrupt identifier.
  const visit = (value: unknown, depth: number): void => {
    // Traverse only the caller-supplied interrupt containers.
    if (depth > 8 || value === null || typeof value !== "object") return; // Bound nested runtime containers.
    if (Array.isArray(value)) {
      value.forEach((item: unknown): void => visit(item, depth + 1));
      return;
    } // Inspect each pending task.
    const record = value as Record<string, unknown>; // Narrow the external wire value.
    const payload = record.value as Record<string, unknown> | undefined; // Native interrupts wrap their tool approval payload.
    if (
      typeof record.id === "string" &&
      payload?.type === "tool_approval" &&
      (payload.name === "request_customer_refund" ||
        payload.name === "approve_customer_refund_complaint")
    )
      found.set(record.id, {
        id: record.id,
        name: payload.name,
        args: (payload.args || {}) as Record<string, unknown>,
        description: String(
          payload.description || "Review this proposed refund action.",
        ),
      }); // Render only the two supported deterministic actions.
    Object.values(record).forEach((item: unknown): void =>
      visit(item, depth + 1),
    ); // Handle task maps and interrupt arrays.
  }; // Finish bounded traversal.
  visit(input, 0); // Start from runtime-owned interrupt containers.
  return [...found.values()]; // Retain each independently reviewable action.
} // End interrupt conversion.

function legacyHistory(state: AgentState): DisplayMessage[] {
  // Keep older conversation checkpoints readable.
  return (state.messages || [])
    .filter(
      (message: Record<string, unknown>): boolean =>
        !(
          (message.additional_kwargs as Record<string, unknown> | undefined)
            ?.lc_source === "summarization"
        ),
    )
    .map(
      (message: Record<string, unknown>, index: number): DisplayMessage => ({
        id: String(message.id || index),
        role:
          message.type === "human"
            ? "user"
            : message.type === "tool"
              ? "tool"
              : "assistant",
        content:
          typeof message.content === "string" && message.type !== "tool"
            ? message.content
            : "",
        images: Array.isArray(message.content)
          ? message.content
              .filter((block: any): boolean => block?.type === "image_url")
              .map((block: any): { url: string } => ({
                url: block.image_url?.url || "",
              }))
          : [],
        name: typeof message.name === "string" ? message.name : undefined,
      }),
    ); // Display available visible text without provider metadata.
} // End legacy adapter.

export function useAgentChat(
  threadId?: string,
  onSelect: (id?: string) => void = (): void => undefined,
  location: string | null = null,
  prepareLocation?: () => Promise<string | null>, // Refresh only before intentional new messages.
  readLocation?: () => string | null, // Honor revocation while conversation creation was pending.
) {
  // Own streaming and recovery for the selected conversation.
  const { account, refresh } = useStore(); // Keep authenticated identity in the existing account lifecycle.
  const token: string | null = accessToken(); // Capture this render's credential.
  const client = useMemo(() => agentClient(), [account?.account_id, token]); // Recreate transport when identity changes.
  const [threads, setThreads] = useState<Conversation[]>([]); // Read history from LangHost rather than browser storage.
  const [thread, setThread] = useState<Conversation | null>(null); // Keep authoritative metadata and status.
  const [history, setHistory] = useState<DisplayMessage[]>([]); // Retain the full display transcript.
  const [interrupts, setInterrupts] = useState<ReviewAction[]>([]); // Restore pending approvals after refresh.
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null); // Combine saved snapshots and live custom events.
  const [partial, setPartial] = useState(""); // Render visible answer tokens while a node is running.
  const [loading, setLoading] = useState(false); // Distinguish checkpoint loading from an empty conversation.
  const [running, setRunning] = useState(false); // Track accepted native work independently of the stream connection.
  const [error, setError] = useState(""); // Preserve useful failures without clearing the composer.
  const [historyError, setHistoryError] = useState(""); // Keep sidebar failures independent of the selected conversation.
  const [hasOlder, setHasOlder] = useState(false); // Keep saved conversations reachable beyond the first native search page.
  const [loadingOlder, setLoadingOlder] = useState(false); // Disable repeated pagination clicks.
  const historyVersion = useRef(0); // Ignore an older page after the sidebar has refreshed.
  const selected = useRef<string | undefined>(threadId); // Reject events for a conversation that is no longer open.
  const active = useRef<{
    thread: string;
    run: string | null;
    controller: AbortController;
    lastEventId?: string;
  } | null>(null); // Own only this page's stream connection.
  const submitting = useRef(false); // Prevent duplicate clicks before React renders a disabled button.
  const stopping = useRef(false); // Allow only one explicit cancellation request at a time.
  const offsets = useRef<Map<string, string>>(new Map()); // Retain resumable stream positions only in this mounted account session.
  selected.current = threadId || selected.current; // A new thread can be selected just before router navigation.
  const current = useCallback(
    (id?: string): boolean =>
      accessToken() === token && (!id || selected.current === id),
    [token],
  ); // Guard decoded events and reads against account changes.

  const list = useCallback(async (): Promise<void> => {
    // Load the signed-in account's history with server ownership filtering.
    const version: number = ++historyVersion.current; // Keep only the newest first-page request.
    try {
      const result = await client.threads.search({
        limit: 100,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      if (current() && version === historyVersion.current) {
        setThreads(result);
        setHasOlder(result.length === 100); // Offer another read when the native page is full.
        setHistoryError("");
      }
    } catch (failure: unknown) {
      if (current())
        setHistoryError(
          failure instanceof Error
            ? failure.message
            : "Could not load conversation history.",
        );
    } // Avoid stale sidebar state after switching accounts.
  }, [client, current]); // Keep the loader stable for one account.

  const older = async (): Promise<void> => {
    // Read more owned history without creating or rerunning work.
    if (loadingOlder || !hasOlder) return; // Keep one page request pending at a time.
    const version: number = historyVersion.current;
    setLoadingOlder(true); // Bind this page to the displayed history snapshot.
    try {
      const result = await client.threads.search({
        limit: 100,
        offset: threads.length,
        sortBy: "updated_at",
        sortOrder: "desc",
      });
      if (current() && version === historyVersion.current) {
        setThreads((previous): Conversation[] => [
          ...new Map(
            [...previous, ...result].map((item): [string, Conversation] => [
              item.thread_id,
              item,
            ]),
          ).values(),
        ]);
        setHasOlder(result.length === 100);
        setHistoryError("");
      }
    } catch (failure: unknown) {
      // Deduplicate threads that moved while runs completed.
      if (current())
        setHistoryError(
          failure instanceof Error
            ? failure.message
            : "Could not load older conversations.",
        );
    } finally {
      // Retain the already loaded page after a failed read.
      if (current()) setLoadingOlder(false);
    } // Release the pagination indicator for this account only.
  }; // End history pagination.

  const load = useCallback(
    async (
      id: string,
    ): Promise<{ activeRun: string | null; waiting: boolean } | null> => {
      // Recover authoritative checkpoint and run state.
      const saved: Conversation = await client.threads.get(id); // A missing or unowned thread must fail visibly.
      const state: ThreadState<AgentState> = await client.threads.getState(id); // Read private presentation channels through the owner-checked native state route.
      const runs = await client.runs.list(id, { limit: 20 }); // Find accepted work without submitting a replacement.
      if (!current(id)) return null; // Ignore a previous account or route's response.
      const actions: ReviewAction[] = readInterrupts(
        Array.isArray(state.tasks) ? state.tasks : saved.interrupts,
      ); // Prefer the current checkpoint; thread metadata can still contain the previous review.
      setThread(saved);
      setHistory(normalizeDisplayHistory(state.values.display_history || legacyHistory(state.values)));
      setInterrupts(actions); // Replace with server-confirmed history and reviews.
      setDiagnostics(state.values.diagnostics || null); // Older checkpoints can have no measurements.
      setPartial(""); // Replace temporary tokens with the complete saved answer.
      const live = runs.find(
        (run): boolean => run.status === "pending" || run.status === "running",
      ); // Keep interrupted reviews separate from active execution.
      setRunning(Boolean(live)); // Closing a tab does not imply cancellation.
      return { activeRun: live?.run_id || null, waiting: actions.length > 0 }; // Supply read-only reconnect information.
    },
    [client, current],
  ); // Never infer completion from a dropped connection.

  const consume = useCallback(
    async (
      id: string,
      events: AsyncIterable<StreamEvent>,
      controller: AbortController,
    ): Promise<boolean> => {
      // Apply native streamed values, tokens, and custom measurements.
      let confirmed = true; // Retain the draft if the stream outcome is uncertain.
      try {
        // Refresh from durable state after success or an uncertain stream failure.
        for await (const event of events) {
          // Read the server's accepted run stream.
          if (!current(id) || controller.signal.aborted) break; // Stop applying data from a different session or route.
          if (active.current && event.id) active.current.lastEventId = event.id; // Preserve reconnect position when the server supplies it.
          if (event.event === "metadata") {
            const metadata = event.data as { run_id?: string };
            if (active.current && metadata.run_id)
              active.current.run = metadata.run_id;
          } // Save accepted identity before later network loss.
          if (active.current?.run && event.id)
            offsets.current.set(active.current.run, event.id); // Rejoin from the last received event without replaying a write.
          if (event.event === "values") {
            const values = event.data as AgentState & {
              __interrupt__?: unknown;
            };
            if (values.display_history) {
              setHistory(normalizeDisplayHistory(values.display_history));
              setPartial("");
            }
            if (values.diagnostics) setDiagnostics(values.diagnostics);
            setInterrupts(readInterrupts(values.__interrupt__ || [])); // Clear a resumed review when the next authoritative values no longer contain it.
          } // Persisted presentation state remains authoritative.
          if (event.event === "custom") {
            const custom = event.data as {
              type?: string;
              diagnostics?: Diagnostics;
            };
            if (custom.type === "optimaval_diagnostics" && custom.diagnostics)
              setDiagnostics(custom.diagnostics);
          } // Show actual live measurements.
          if (
            event.event === "messages" ||
            event.event === "messages-tuple" ||
            event.event === "messages/partial"
          ) {
            const data = event.data as unknown[];
            const message = (Array.isArray(data) ? data[0] : data) as
              | { content?: unknown; type?: string; role?: string }
              | undefined;
            if (
              typeof message?.content === "string" &&
              message.type !== "tool" &&
              message.type !== "human"
            )
              setPartial((previous: string): string =>
                event.event === "messages/partial"
                  ? (message.content as string)
                  : previous + message.content,
              );
          } // Render only visible answer text.
          if (event.event === "error") {
            const failure = event.data as { message?: string };
            throw new Error(failure.message || "The agent run failed.");
          } // Do not invent a successful response.
        } // Finish the received stream.
      } catch (failure: unknown) {
        // A disconnected stream can still have accepted work on the server.
        confirmed = false; // Never clear a failed or uncertain submission automatically.
        if (current(id) && !controller.signal.aborted)
          setError(
            `${failure instanceof Error ? failure.message : "The connection was interrupted."} Use Recover status before sending again.`,
          ); // Keep the original draft and avoid write retries.
      } finally {
        // Recover even when the server interrupted for review.
        if (active.current?.controller === controller) active.current = null; // Do not clear a replacement stream.
        if (current(id) && !controller.signal.aborted) {
          try {
            await load(id);
            await list();
            await refresh();
          } catch {
            confirmed = false;
            setError(
              "Could not confirm the latest run status. Use Recover status before sending again.",
            );
          }
        } // Refresh account wallet and order records after committed tools.
      } // End durable recovery.
      return confirmed && current(id) && !controller.signal.aborted; // Clear only a confirmed submission in its originating session.
    },
    [current, load, list, refresh],
  ); // Keep each stream bound to its originating account.

  const reconnect = useCallback(
    async (id: string, run: string): Promise<void> => {
      // Rejoin accepted work without issuing a write.
      if (active.current?.thread === id) return; // Keep one reader per selected conversation.
      const controller = new AbortController(); // Detach this reader on navigation only.
      active.current = { thread: id, run, controller }; // Track Stop and later reconnect requests.
      setRunning(true); // Show that accepted work continues.
      await consume(
        id,
        client.runs.joinStream(id, run, {
          lastEventId: offsets.current.get(run), // Resume from the last event when this page has already read the run.
          signal: controller.signal,
          cancelOnDisconnect: false,
          streamMode: ["values", "messages-tuple", "custom"],
        }),
        controller,
      ); // Use native read-only stream joining.
    },
    [client, consume],
  ); // Preserve account-scoped reconnect behavior.

  useEffect(() => {
    // Restore history and the selected conversation after refresh.
    selected.current = threadId; // Make late events from an earlier route inapplicable.
    setError("");
    setPartial("");
    setThread(null);
    setHistory([]);
    setInterrupts([]);
    setDiagnostics(null);
    setRunning(false); // Clear prior route presentation immediately.
    void list(); // Load only the current owner's conversations.
    if (threadId) {
      setLoading(true);
      void load(threadId)
        .then((result): void => {
          if (result?.activeRun && current(threadId) && !active.current)
            void reconnect(threadId, result.activeRun);
        })
        .catch((failure: unknown): void => {
          if (current(threadId))
            setError(
              failure instanceof Error
                ? failure.message
                : "Conversation not found.",
            );
        })
        .finally((): void => {
          if (current(threadId)) setLoading(false);
        });
    } // Restore a review or active run without a new submission.
    return (): void => {
      const stream = active.current;
      if (stream && stream.thread === threadId) {
        stream.controller.abort();
        active.current = null;
      }
    }; // Detach streams while accepted backend work continues.
  }, [threadId, list, load, current, reconnect]); // Every callback is stable within one authenticated session.

  const create = async (
    mode: SecurityMode,
    thinking: ThinkingMode,
    title = "New conversation",
  ): Promise<Conversation> => {
    // Create a durable conversation with fixed graph association.
    const created = await client.threads.create({
      metadata: {
        application: "optimaval",
        title: title.slice(0, 120),
        security_mode: mode,
        thinking_mode: thinking,
        graph_id: GRAPHS[mode],
      },
    }); // Server overwrites owner metadata.
    if (current()) {
      selected.current = created.thread_id;
      setThread(created);
      setHistory([]);
      onSelect(created.thread_id);
      await list();
    } // Deep-link the newly created conversation.
    return created; // Sending can use the accepted identifier immediately.
  }; // End creation.

  const execute = async (
    id: string,
    target: Conversation,
    input: AgentState | undefined,
    command?: { resume: Record<string, unknown> },
    currentLocation: string | null = location, // Use a fresh fix without waiting for a render.
  ): Promise<boolean> => {
    // Submit one new turn or one review decision.
    const controller = new AbortController(); // This signal detaches the browser reader without cancelling accepted work.
    active.current = { thread: id, run: null, controller }; // The metadata event supplies the accepted run identifier.
    setRunning(true);
    setError("");
    setPartial(""); // Expose immediate in-flight feedback.
    const thinking: ThinkingMode = (target.metadata?.thinking_mode ||
      "off") as ThinkingMode; // Use the saved conversation preference.
    const events = client.runs.stream(id, GRAPHS.secure, {
      ...(input ? { input } : {}),
      ...(command ? { command } : {}),
      context: {
        thinking_mode: thinking,
        user_timezone:
          Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        current_location_address: readLocation
          ? readLocation()
          : currentLocation,
      },
      streamMode: ["values", "messages-tuple", "custom"],
      streamResumable: true,
      onDisconnect: "continue",
      multitaskStrategy: "reject",
      signal: controller.signal,
    }); // Never send identity or removed middleware flags.
    return consume(id, events, controller); // Never retry this write automatically.
  }; // End execution.

  const send = async (
    text: string,
    mode: SecurityMode,
    thinking: ThinkingMode,
    images: ChatImage[] = [],
  ): Promise<boolean> => {
    // Preserve the draft unless the turn reaches a known checkpoint.
    if (
      submitting.current ||
      running ||
      interrupts.length ||
      (!text.trim() && !images.length)
    )
      return false; // Prevent duplicate or overlapping actions in this conversation.
    submitting.current = true; // Guard the gap before React renders pending controls.
    try {
      const currentLocation: string | null = prepareLocation
        ? await prepareLocation()
        : location; // Keep the draft while one refresh completes.
      if (!current()) return false; // Never submit a previous account's queued message.
      // Start a new fixed-mode history when using the empty composer.
      const target: Conversation =
        thread ||
        (await create(
          mode,
          thinking,
          text.trim().replace(/\s+/g, " ").slice(0, 80) || "Image conversation",
        )); // Derive a title without a model call.
      const id: string = target.thread_id; // Use the accepted backend identifier.
      if (!current()) return false; // Account changes during thread creation must also cancel the queued turn.
      return await execute(
        id,
        target,
        {
          messages: [
            {
              role: "user",
              content: imageContent(text, images),
              id: crypto.randomUUID(),
            },
          ],
        },
        undefined,
        currentLocation,
      ); // Let the backend assign identity and enforce policy.
    } catch (failure: unknown) {
      if (current())
        setError(
          failure instanceof Error
            ? failure.message
            : "Could not submit the message.",
        );
      return false;
    } finally {
      // Retain form values after failure.
      submitting.current = false;
    } // Release only this UI submission guard.
  }; // End message submission.

  const review = async (
    action: ReviewAction,
    decision: "approve" | "edit" | "reject",
    args?: Record<string, unknown>,
    reason?: string,
  ): Promise<void> => {
    // Resume one actual per-call interrupt.
    if (!thread || submitting.current || running) return; // Prevent duplicate decisions.
    submitting.current = true; // Keep rapid clicks from submitting twice.
    try {
      const choice: Record<string, unknown> =
        decision === "edit"
          ? { type: decision, edited_action: { name: action.name, args } }
          : decision === "reject"
            ? {
                type: decision,
                message: reason || "The user rejected this action.",
              }
            : { type: decision };
      await execute(thread.thread_id, thread, undefined, {
        resume: { [action.id]: choice },
      });
    } finally {
      // Keep tool name and interrupt association fixed.
      submitting.current = false;
    } // The final checkpoint restores any remaining pending cards.
  }; // End review submission.

  const stop = async (): Promise<void> => {
    // Interrupt accepted execution without rolling back committed actions.
    if (!threadId || stopping.current) return; // There is no accepted run in a draft conversation.
    stopping.current = true; // Keep repeated clicks from issuing duplicate cancellations.
    try {
      const pending = active.current; // A click can arrive before the stream acknowledges acceptance.
      const deadline: number = Date.now() + 10000; // Bound the wait for a native run identifier.
      while (
        pending &&
        active.current === pending &&
        !pending.run &&
        !pending.controller.signal.aborted &&
        current(threadId) &&
        Date.now() < deadline
      ) {
        await new Promise<void>((resolve): void => {
          window.setTimeout(resolve, 50);
        }); // Wait for metadata without resubmitting the message.
      } // A completed or failed stream also ends the wait.
      if (!current(threadId)) return; // Do not apply another account's or conversation's response.
      const runs = await client.runs.list(threadId, { limit: 20 });
      const live = runs.find(
        (run): boolean => run.status === "pending" || run.status === "running",
      );
      if (live)
        await client.runs.cancel(threadId, live.run_id, true, "interrupt");
      else if (active.current?.thread === threadId && !active.current.run)
        throw new Error(
          "The server has not confirmed the run yet. Use Recover status before sending again.",
        ); // Preserve an uncertain outcome instead of claiming cancellation.
      await load(threadId);
    } catch (failure: unknown) {
      if (current(threadId))
        setError(
          failure instanceof Error
            ? failure.message
            : "Could not stop the run. Recover its status.",
        );
    } finally {
      stopping.current = false; // Permit a later deliberate cancellation after status recovery.
    } // Resolve accepted status before another write.
  }; // End cancellation.

  const update = async (metadata: {
    title?: string;
    thinking_mode?: ThinkingMode;
  }): Promise<void> => {
    // Permit only editable metadata through the native endpoint.
    if (!thread || running || interrupts.length) return; // Keep pending execution settings immutable.
    try {
      const result = await client.threads.update(thread.thread_id, {
        metadata,
      });
      if (current(thread.thread_id)) {
        setThread(result as Conversation);
        await list();
      }
    } catch (failure: unknown) {
      if (current())
        setError(
          failure instanceof Error
            ? failure.message
            : "Could not update conversation settings.",
        );
      throw failure;
    } // Retain the previous confirmed preference on failure.
  }; // End metadata updates.

  const rename = async (id: string, title: string): Promise<void> => {
    await client.threads.update(id, { metadata: { title } });
    if (current()) {
      if (id === threadId) await load(id);
      await list();
    }
  }; // Rename the clicked owned row without changing selection.

  const remove = async (id: string): Promise<void> => {
    // Delete only after the interface's confirmation dialog.
    await client.threads.delete(id); // Backend rejects another account's target and active runs.
    if (current()) {
      if (id === threadId) onSelect(undefined);
      await list();
    } // Refresh history after confirmed deletion.
  }; // End conversation deletion.

  const recover = async (): Promise<void> => {
    // Resolve an uncertain submission without another write.
    if (!threadId) {
      await list();
      return;
    } // A new conversation has no native run to recover.
    try {
      const result = await load(threadId);
      setError("");
      if (result?.activeRun) void reconnect(threadId, result.activeRun);
    } catch (failure: unknown) {
      if (current())
        setError(
          failure instanceof Error
            ? failure.message
            : "Could not recover the conversation.",
        );
    } // Keep retrying limited to explicit reads.
  }; // End read recovery.

  return {
    threads,
    thread,
    history,
    interrupts,
    diagnostics,
    partial,
    loading,
    running,
    error,
    historyError,
    hasOlder,
    loadingOlder,
    older,
    send,
    review,
    stop,
    update,
    remove,
    rename,
    recover,
    list,
  }; // Expose presentation operations without raw checkpoint mutation.
} // End chat state hook.
