import { ChatImageHistory } from "../components/ChatImageHistory"; // Render persisted image prompts on both surfaces.
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
  type CSSProperties,
} from "react"; // Build the workspace with existing React state primitives.
import { NavLink, useLocation } from "react-router-dom"; // Preserve direct links for all subpages and conversations.
import ReactMarkdown from "react-markdown"; // Render assistant text safely without raw HTML.
import remarkGfm from "remark-gfm"; // Support ordinary tables and lists in answers.
import { useStore } from "../context/StoreContext"; // Reuse customer and seller account login.
import { readInterrupts } from "../hooks/useAgentChat"; // Keep native streaming and ownership state outside presentation.
import { optimavalApi } from "../lib/optimaval"; // Call protected management endpoints directly.
import {
  ConfirmDialog,
  errorMessage,
  formatTimestamp,
  OptimavalMark,
  useDrawerFocus,
} from "../components/OptimavalShared"; // Reuse accessible dialogs and presentation helpers.
import { OptimavalDiagnostics } from "../components/OptimavalDiagnostics"; // Mount polling only when the separate panel is open.
import { LocationAttribution } from "../components/LocationAttribution"; // Credit resolved location in both full and compact chat.
import type {
  DocumentsResponse,
  MemoryRecord,
  MemoryResponse,
  MemoryType,
  ReviewAction,
  ThinkingMode,
  UploadedDocument,
} from "../types/optimaval"; // Match declared backend contracts.
import {
  useOptimaval,
  type AgentChatController,
} from "../context/OptimavalContext"; // Reuse one controller between both chat surfaces.
import { useResizableWidth } from "../hooks/useResizableWidth"; // Support pointer and keyboard sidebar resizing.
import "../optimaval.css"; // Keep the workspace design separate from existing storefront layouts.

const THINKING: ThinkingMode[] = ["off", "low", "high", "max"]; // Offer the existing provider choices.
const MEMORY_TYPES: MemoryType[] = ["semantic", "episodic", "procedural"]; // Show exactly three memory cards.
const MEMORY_LABELS: Record<MemoryType, string> = {
  semantic: "Facts & preferences",
  episodic: "Experiences & outcomes",
  procedural: "Instructions & workflows",
}; // Explain unfamiliar category names consistently.

export function ReviewCard({
  action,
  running,
  onReview,
}: {
  action: ReviewAction;
  running: boolean;
  onReview: (
    action: ReviewAction,
    decision: "approve" | "edit" | "reject",
    args?: Record<string, unknown>,
    reason?: string,
  ) => Promise<void>;
}): ReactNode {
  // Bind every decision to a durable native interrupt.
  const [editing, setEditing] = useState(false); // Show only the declared tool fields when editing.
  const [identifier, setIdentifier] = useState(
    String(action.args.order_id || action.args.complaint_id || ""),
  ); // Preserve proposed identifiers until the user changes them.
  const [description, setDescription] = useState(
    String(action.args.description || ""),
  ); // Keep the refund-request explanation editable.
  const [reason, setReason] = useState(""); // Let a rejection explain the user's decision.
  const [busy, setBusy] = useState(false); // Disable duplicate approval clicks immediately.
  const [error, setError] = useState(""); // Retain edited values after failures.
  const pending = useRef(false); // Guard the same render's rapid clicks.
  const request: boolean = action.name === "request_customer_refund"; // Restrict the argument form to the current supported tool.
  const submit = async (
    decision: "approve" | "edit" | "reject",
  ): Promise<void> => {
    // Submit one explicit review decision.
    if (pending.current || running) return; // Preserve native per-call review semantics.
    if (
      decision === "edit" &&
      (!/^[1-9]\d*$/.test(identifier) || (request && !description.trim()))
    ) {
      setError("Enter a positive identifier and a nonblank description.");
      return;
    } // Reject invalid edits before resuming.
    pending.current = true;
    setBusy(true);
    setError(""); // Expose progress without closing the card prematurely.
    try {
      await onReview(
        action,
        decision,
        request
          ? { order_id: Number(identifier), description: description.trim() }
          : { complaint_id: Number(identifier) },
        reason.trim(),
      );
    } catch (failure: unknown) {
      setError(errorMessage(failure));
    } finally {
      pending.current = false;
      setBusy(false);
    } // Keep the card until the backend resolves its interrupt.
  }; // End decision submission.
  return (
    <section className="ov-review" aria-label="Refund action review">
      <div className="ov-review-heading">
        <span className="ov-review-icon" aria-hidden="true">
          ✓
        </span>
        <div>
          <p className="ov-eyebrow">YOUR APPROVAL IS REQUIRED</p>
          <h3>
            {request
              ? "Request a customer refund"
              : "Approve a refund complaint"}
          </h3>
        </div>
        <span className="ov-badge">Paused</span>
      </div>
      <p className="ov-small ov-muted">
        The agent proposed this action. The database operation waits for your
        decision.
      </p>
      {editing ? (
        <div className="ov-review-fields">
          <label>
            {request ? "Order ID" : "Complaint ID"}
            <input
              inputMode="numeric"
              value={identifier}
              onChange={(event): void => setIdentifier(event.target.value)}
              disabled={busy || running}
            />
          </label>
          {request && (
            <label>
              Description
              <textarea
                value={description}
                onChange={(event): void => setDescription(event.target.value)}
                disabled={busy || running}
              />
            </label>
          )}
        </div>
      ) : (
        <dl className="ov-review-summary">
          <div>
            <dt>{request ? "Order" : "Complaint"}</dt>
            <dd>#{identifier}</dd>
          </div>
          {request && (
            <div>
              <dt>Description</dt>
              <dd>{description}</dd>
            </div>
          )}
        </dl>
      )}
      <label className="ov-review-reason">
        Optional rejection reason
        <input
          value={reason}
          onChange={(event): void => setReason(event.target.value)}
          placeholder="Explain why this action should not run"
          disabled={busy || running}
        />
      </label>
      {error && (
        <p role="alert" className="ov-error">
          {error}
        </p>
      )}
      <div className="ov-review-actions">
        <button
          className="ov-button ov-button-primary"
          disabled={busy || running}
          onClick={(): void => {
            void submit(editing ? "edit" : "approve");
          }}
        >
          {busy
            ? "Submitting decision…"
            : editing
              ? "Approve edited action"
              : "Approve"}
        </button>
        <button
          className="ov-button ov-button-quiet"
          disabled={busy || running}
          onClick={(): void => setEditing(!editing)}
        >
          {editing ? "Cancel edit" : "Edit"}
        </button>
        <button
          className="ov-button ov-button-danger-outline"
          disabled={busy || running}
          onClick={(): void => {
            void submit("reject");
          }}
        >
          Reject
        </button>
      </div>
      <p className="ov-small ov-muted">
        Account identity and refund amount are set by the backend.
      </p>
    </section>
  ); // Keep financial decisions explicit and keyboard accessible.
} // End review card.

export function ChatPage({
  compact = false,
}: {
  compact?: boolean;
}): ReactNode {
  // Render whichever surface currently owns the same controller.
  const { chat } = useOptimaval(); // The lazy controller loads after the first chat opening.
  if (!chat)
    return (
      <p className="ov-loading" role="status">
        Opening your conversation...
      </p>
    ); // Keep hook ordering stable during startup.
  return <ChatContent compact={compact} chat={chat} />; // Mount presentation without remounting the transport.
} // End the shared chat entrypoint.

function ChatContent({
  compact,
  chat,
}: {
  compact: boolean;
  chat: AgentChatController;
}): ReactNode {
  // Keep native state outside route presentation.
  const { account } = useStore(); // Choose account-appropriate example prompts.
  const {
    threadId,
    select,
    thinking,
    setThinking,
    images,
    setImages,
    addImages,
    imageError,
    imagesPending,
    draft,
    setDraft,
    sending,
    setSending,
  } = useOptimaval(); // Transfer drafts and submission state between views.
  const imagePicker = useRef<HTMLInputElement>(null); // Trigger the accessible image picker.
  const layout = useRef<HTMLDivElement>(null); // Measure the actual chat container rather than the viewport.
  const [available, setAvailable] = useState<number>(window.innerWidth); // Bound resizing to the rendered chat width.
  useEffect(() => {
    if (!layout.current) return;
    const observer = new ResizeObserver((entries): void =>
      setAvailable(entries[0].contentRect.width),
    );
    observer.observe(layout.current);
    return (): void => observer.disconnect();
  }, []); // Re-clamp when the storefront or viewport changes.
  const [diagnosticsOpen, setDiagnosticsOpen] = useState(false); // Keep measurements hidden by default.
  const sidebar = useResizableWidth(
    "cd_optimaval_history_width_v1",
    258,
    200,
    Math.min(
      420,
      available - 488 - (diagnosticsOpen && window.innerWidth > 1200 ? 320 : 0),
    ),
  ); // Preserve at least 480 pixels for chat plus its divider.
  const [dialogTarget, setDialogTarget] = useState<string | null>(null); // Bind row actions to the clicked conversation.
  const [historyOpen, setHistoryOpen] = useState(false); // Use a drawer for mobile history.
  const [dialog, setDialog] = useState<"rename" | "delete" | null>(null); // Confirm history-management actions.
  const [title, setTitle] = useState(""); // Retain rename input after a failure.
  const [mutationBusy, setMutationBusy] = useState(false); // Prevent duplicate management requests.
  const [mutationError, setMutationError] = useState(""); // Keep dialog failures visible.
  const [copied, setCopied] = useState<string | null>(null); // Give visible confirmation for copied answers.
  const historyPanel = useDrawerFocus(historyOpen, 760, (): void =>
    setHistoryOpen(false),
  ); // Make mobile conversation history keyboard accessible.
  const scrollArea = useRef<HTMLDivElement>(null); // Scroll the conversation rather than the entire website.
  const follow = useRef(true); // Preserve the reader's position when inspecting older messages.
  useEffect((): void => {
    setHistoryOpen(false);
  }, [threadId]); // Close the mobile picker after selection.
  useEffect((): void => {
    if (follow.current)
      scrollArea.current?.scrollTo({
        top: scrollArea.current.scrollHeight,
        behavior: "instant",
      });
  }, [chat.history, chat.partial, chat.interrupts]); // Follow new messages until the reader scrolls upward.
  const locked: boolean = chat.running || chat.interrupts.length > 0 || sending; // Freeze settings during active work or review.
  const examples: string[] =
    account?.role === "seller"
      ? [
          "Show my pending refund complaints",
          "Find information in my store documents",
          "Help me review a refund complaint",
        ]
      : [
          "Help me find my recent orders",
          "What is the refund policy?",
          "Help me request a refund",
        ]; // Keep examples relevant to account role.
  const send = async (): Promise<void> => {
    // Submit only when the user presses Send or Enter.
    if ((!draft.trim() && !images.length) || locked || imagesPending) return; // Avoid empty or duplicate turns.
    const message: string = draft;
    const submittedImages = images; // Snapshot attachments before awaiting native acceptance.
    setSending(true);
    follow.current = true; // Preserve the submitted text until the outcome is known.
    try {
      const success: boolean = await chat.send(
        message,
        "secure",
        thinking,
        submittedImages,
      );
      if (success) {
        setImages((current) =>
          current.filter(
            (image) =>
              !submittedImages.some((submitted) => submitted.id === image.id),
          ),
        ); // Clear only accepted attachments.
        setDraft((current: string): string =>
          current === message ? "" : current,
        );
      }
    } finally {
      setSending(false);
    } // Retain any newer draft and all failed submissions.
  }; // End composer submission.
  const mutate = async (): Promise<void> => {
    // Confirm a rename or deletion.
    if (!dialogTarget || mutationBusy) return; // Require a known owned thread.
    setMutationBusy(true);
    setMutationError(""); // Retain dialog content until success.
    try {
      if (dialog === "rename") await chat.rename(dialogTarget, title.trim());
      else {
        await chat.remove(dialogTarget);
        if (dialogTarget === threadId) setDraft("");
      }
      setDialog(null);
    } catch (failure: unknown) {
      setMutationError(errorMessage(failure));
    } finally {
      setMutationBusy(false);
    } // Preserve useful errors for a retry.
  }; // End history mutation.
  return (
    <div
      ref={layout}
      style={{ "--ov-history-width": `${sidebar.width}px` } as CSSProperties}
      className={`ov-chat-layout ${compact ? "ov-compact-chat" : ""} ${diagnosticsOpen ? "ov-has-diagnostics" : ""}`}
    >
      {!compact && (
        <>
          <button
            className={`ov-drawer-shade ${historyOpen ? "ov-visible" : ""}`}
            aria-label="Close conversation history"
            onClick={(): void => setHistoryOpen(false)}
          />
          <aside
            ref={historyPanel}
            tabIndex={-1}
            className={`ov-history ${historyOpen ? "ov-drawer-open" : ""}`}
            aria-label="Conversation history"
          >
            <div className="ov-panel-heading">
              <p className="ov-eyebrow">YOUR CONVERSATIONS</p>
              <button
                className="ov-icon-button ov-mobile-only"
                aria-label="Close history"
                onClick={(): void => setHistoryOpen(false)}
              >
                ×
              </button>
            </div>
            <button
              className="ov-new-chat"
              onClick={(): void => {
                select(undefined);
                setHistoryOpen(false);
              }}
            >
              ＋ <span>New conversation</span>
            </button>
            {chat.historyError && (
              <p role="alert" className="ov-error">
                Could not load history.{" "}
                <button
                  onClick={(): void => {
                    void chat.list();
                  }}
                >
                  Retry
                </button>
              </p>
            )}
            <div
              className="ov-thread-list"
              role="list"
              aria-label="Saved conversations"
            >
              {chat.threads.length ? (
                chat.threads.map((item): ReactNode => {
                  const currentRow: boolean = item.thread_id === threadId; // The open controller has fresher checkpoint/run state than the history search.
                  const pendingReview: boolean = currentRow
                    ? chat.interrupts.length > 0
                    : readInterrupts(item.interrupts).length > 0; // Stopped runs also have native interrupted status.
                  const inProgress: boolean = currentRow
                    ? chat.running || sending || chat.loading
                    : item.status === "busy"; // Do not keep completed row actions disabled by a stale search snapshot.
                  const unavailable: boolean = inProgress || pendingReview; // Preserve restrictions on actual unfinished work.
                  return (
                    <div
                      key={item.thread_id}
                      role="listitem"
                      className={`ov-thread-row ${item.thread_id === threadId ? "ov-thread-selected" : ""}`}
                    >
                      <button
                        className="ov-thread"
                        aria-current={
                          item.thread_id === threadId ? "true" : undefined
                        }
                        onClick={(): void => {
                          select(item.thread_id);
                          setHistoryOpen(false);
                        }}
                      >
                        <span className="ov-thread-symbol" aria-hidden="true">
                          ◌
                        </span>
                        <span>
                          <strong>
                            {String(item.metadata?.title || "Conversation")}
                          </strong>
                          <small>
                            {pendingReview
                              ? "Waiting for review"
                              : inProgress
                                ? "Running"
                                : item.status === "interrupted"
                                  ? "Stopped"
                                  : new Date(
                                      item.updated_at,
                                    ).toLocaleDateString(undefined, {
                                      month: "short",
                                      day: "numeric",
                                    })}
                          </small>
                        </span>
                      </button>
                      <div className="ov-thread-actions">
                        <button
                          className="ov-icon-button"
                          title="Rename conversation"
                          aria-label="Rename conversation"
                          disabled={unavailable}
                          onClick={(): void => {
                            setDialogTarget(item.thread_id);
                            setTitle(
                              String(item.metadata?.title || "Conversation"),
                            );
                            setMutationError("");
                            setDialog("rename");
                          }}
                        >
                          <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.6"
                            aria-hidden="true"
                          >
                            <path d="m15 4 5 5M4 20l5-1L21 7a2 2 0 0 0-4-4L5 15Z" />
                          </svg>
                        </button>
                        <button
                          className="ov-icon-button"
                          title="Delete conversation"
                          aria-label="Delete conversation"
                          disabled={unavailable}
                          onClick={(): void => {
                            setDialogTarget(item.thread_id);
                            setMutationError("");
                            setDialog("delete");
                          }}
                        >
                          <svg
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="1.6"
                            aria-hidden="true"
                          >
                            <path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7" />
                          </svg>
                        </button>
                      </div>
                    </div>
                  );
                })
              ) : (
                <p className="ov-small ov-muted ov-history-empty">
                  Your saved conversations will appear here.
                </p>
              )}
              {chat.hasOlder && (
                <button
                  className="ov-button ov-button-quiet"
                  disabled={chat.loadingOlder}
                  onClick={(): void => {
                    void chat.older();
                  }}
                >
                  {chat.loadingOlder
                    ? "Loading history..."
                    : "Load older conversations"}
                </button>
              )}
            </div>
            <div className="ov-history-foot">
              <span className="ov-avatar">
                {account?.name.charAt(0).toUpperCase()}
              </span>
              <div>
                <strong>{account?.name}</strong>
                <small>
                  {account?.role === "seller"
                    ? "Seller workspace"
                    : "Customer workspace"}
                </small>
              </div>
            </div>
          </aside>
          <div
            {...sidebar.separator}
            aria-label="Resize conversation panel"
            className="ov-resize-divider ov-history-divider"
          />
        </>
      )}
      <section className="ov-conversation" aria-label="Agent chat">
        <div className="ov-conversation-settings">
          {compact ? (
            <>
              <select
                aria-label="Conversations"
                value={threadId || ""}
                onChange={(event): void =>
                  select(event.target.value || undefined)
                }
              >
                <option value="">New conversation</option>
                {chat.threads
                  .map(
                    (item): ReactNode => (
                      <option value={item.thread_id} key={item.thread_id}>
                        {String(item.metadata?.title || "Conversation")}
                      </option>
                    ),
                  )}
              </select>
              <button
                className="ov-icon-button"
                aria-label="New conversation"
                title="New conversation"
                onClick={(): void => select(undefined)}
              >
                ＋
              </button>
            </>
          ) : (
            <>
              <button
                className="ov-icon-button ov-mobile-only"
                aria-label="Open conversation history"
                onClick={(): void => setHistoryOpen(true)}
              >
                ☰
              </button>{" "}

            </>
          )}
          <span className="ov-settings-divider" />
          <label>
            Thinking
            <select
              aria-label="Thinking mode"
              value={String(chat.thread?.metadata?.thinking_mode || thinking)}
              disabled={locked}
              onChange={(event): void => {
                const value = event.target.value as ThinkingMode;
                if (chat.thread)
                  void chat
                    .update({ thinking_mode: value })
                    .catch(() => undefined);
                else setThinking(value);
              }}
            >
              {THINKING.map(
                (value: ThinkingMode): ReactNode => (
                  <option value={value} key={value}>
                    {value.charAt(0).toUpperCase() + value.slice(1)}
                  </option>
                ),
              )}
            </select>
          </label>
          {!compact && (
            <button
              className={`ov-diagnostics-toggle ${diagnosticsOpen ? "ov-active" : ""}`}
              aria-expanded={diagnosticsOpen}
              onClick={(): void => setDiagnosticsOpen(!diagnosticsOpen)}
            >
              {diagnosticsOpen ? "Hide diagnostics" : "Show diagnostics"}
            </button>
          )}
        </div>

        <div
          className="ov-messages"
          ref={scrollArea}
          onScroll={(): void => {
            const element = scrollArea.current;
            if (element)
              follow.current =
                element.scrollHeight -
                  element.scrollTop -
                  element.clientHeight <
                100;
          }}
          aria-live="polite"
          aria-relevant="additions text"
        >
          {chat.loading && (
            <p role="status" className="ov-muted ov-loading">
              Opening your conversation…
            </p>
          )}
          {!chat.loading && !chat.history.length && !chat.running && (
            <div className="ov-chat-empty">
              <OptimavalMark />
              <p className="ov-eyebrow">A COMMON DAYS COMPANION</p>
              <h3>How can I help you today?</h3>
              <p>
                From finding the right information to reviewing a refund,
                <br className="ov-desktop-only" /> Optimaval brings your store
                and your conversation together.
              </p>
              <div className="ov-prompt-grid">
                {examples.map(
                  (example: string, index: number): ReactNode => (
                    <button
                      key={example}
                      className="ov-prompt"
                      onClick={(): void => setDraft(example)}
                    >
                      <span aria-hidden="true">{["⌕", "▤", "↗"][index]}</span>
                      <span>{example}</span>
                      <small aria-hidden="true">↗</small>
                    </button>
                  ),
                )}
              </div>
            </div>
          )}
          {chat.history.map((message): ReactNode => {
            if (message.role === "tool")
              return (
                <div
                  className={`ov-tool-result ${message.status === "error" || message.decision === "deny" ? "ov-tool-failed" : ""}`}
                  key={message.id}
                >
                  <span aria-hidden="true">
                    {message.status === "error" || message.decision === "deny"
                      ? "!"
                      : "✓"}
                  </span>
                  <div>
                    <strong>{message.name?.replace(/_/g, " ")}</strong>
                    <small>
                      {message.status === "error" || message.decision === "deny"
                        ? "Action did not complete"
                        : "Completed"}
                    </small>
                    {message.sources?.map(
                      (source: string): ReactNode => (
                        <span className="ov-source" key={source}>
                          {source.replace(/^Source: /, "")}
                        </span>
                      ),
                    )}
                    {message.content && (
                      <details>
                        <summary>Action result</summary>
                        <pre>{message.content}</pre>
                      </details>
                    )}
                  </div>
                </div>
              );
            return (
              <div
                className={`ov-message ov-message-${message.role}`}
                key={message.id}
              >
                {message.role === "assistant" && <OptimavalMark small />}
                <div className="ov-message-body">
                  <ChatImageHistory images={message.images} />
                  {message.content && (
                    <>
                      <div className="ov-message-label">
                        {message.role === "user" ? "YOU" : "OPTIMAVAL"}
                      </div>
                      <div className="ov-markdown">
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            a: ({ children, href }): ReactNode => (
                              <a
                                href={href}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                {children}
                              </a>
                            ),
                          }}
                        >
                          {message.content}
                        </ReactMarkdown>
                      </div>
                      {message.role === "assistant" && (
                        <button
                          className="ov-copy"
                          onClick={(): void => {
                            void navigator.clipboard
                              .writeText(message.content)
                              .then((): void => setCopied(message.id));
                          }}
                          aria-label="Copy assistant answer"
                        >
                          {copied === message.id ? "Copied" : "Copy answer"}
                        </button>
                      )}
                    </>
                  )}
                  {message.tool_calls?.map(
                    (call): ReactNode => (
                      <div className="ov-tool-request" key={call.id}>
                        <span aria-hidden="true">↳</span>
                        {call.name.replace(/_/g, " ")}
                      </div>
                    ),
                  )}
                </div>
              </div>
            );
          })}
          {chat.partial && (
            <div className="ov-message ov-message-assistant">
              <OptimavalMark small />
              <div className="ov-message-body">
                <div className="ov-message-label">OPTIMAVAL</div>
                <div className="ov-markdown">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {chat.partial}
                  </ReactMarkdown>
                  <span className="ov-caret" />
                </div>
              </div>
            </div>
          )}
          {chat.interrupts.map(
            (action: ReviewAction): ReactNode => (
              <ReviewCard
                key={action.id}
                action={action}
                running={chat.running || sending}
                onReview={chat.review}
              />
            ),
          )}
          {chat.running && !chat.partial && (
            <p role="status" className="ov-working">
              <span className="ov-live-dot" /> Optimaval is working…
            </p>
          )}
        </div>
        {chat.error && (
          <div role="alert" className="ov-chat-error">
            {chat.error}{" "}
            <button
              onClick={(): void => {
                void chat.recover();
              }}
            >
              Recover status
            </button>
          </div>
        )}
        <div className="ov-composer-area">
          <p className="ov-run-status" role="status">
            {chat.interrupts.length
              ? "Waiting for your review"
              : chat.running
                ? "Optimaval is working..."
                : ""}
          </p>
          <form
            className="ov-composer"
            onDragOver={(event): void => {
              if (event.dataTransfer.types.includes("Files"))
                event.preventDefault();
            }}
            onDrop={(event): void => {
              event.preventDefault();
              if (!locked) void addImages(Array.from(event.dataTransfer.files));
            }}
            onPaste={(event): void => {
              const files: File[] = Array.from(event.clipboardData.files);
              if (files.length && !locked) {
                event.preventDefault();
                void addImages(files);
              }
            }}
            onSubmit={(event: FormEvent): void => {
              event.preventDefault();
              void send();
            }}
          >
            <label className="sr-only" htmlFor="optimaval-message">
              Message Optimaval
            </label>
            <input
              ref={imagePicker}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              hidden
              aria-label="Choose chat images"
              onChange={(event): void => {
                void addImages(Array.from(event.target.files || []));
                event.target.value = "";
              }}
            />
            {images.length > 0 && (
              <div className="ov-image-drafts">
                {images.map(
                  (image): ReactNode => (
                    <div key={image.id}>
                      <img src={image.url} alt={image.name} />
                      <span title={image.name}>{image.name}</span>
                      <button
                        type="button"
                        disabled={locked}
                        aria-label={`Remove ${image.name}`}
                        onClick={(): void =>
                          setImages((current) =>
                            current.filter((item) => item.id !== image.id),
                          )
                        }
                      >
                        &times;
                      </button>
                    </div>
                  ),
                )}
              </div>
            )}
            {imageError && (
              <p role="alert" className="ov-image-error">
                {imageError}
              </p>
            )}
            {imagesPending && <p role="status">Preparing Images...</p>}
            <textarea
              id="optimaval-message"
              placeholder={
                chat.interrupts.length
                  ? "Review the proposed action above to continue"
                  : "Ask Optimaval about your orders, documents, or refunds…"
              }
              value={draft}
              onChange={(event): void => setDraft(event.target.value)}
              disabled={chat.interrupts.length > 0 || sending}
              rows={2}
              onKeyDown={(event): void => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  void send();
                }
              }}
            />
            <div className="ov-attachment-controls">
              <button
                className="ov-button ov-button-quiet"
                type="button"
                disabled={locked || imagesPending || images.length >= 4}
                onClick={(): void => imagePicker.current?.click()}
              >
                Attach Images
              </button>
              <small>4 images max / 5 MiB each / JPEG, PNG, WebP</small>
            </div>
            <p className="ov-image-disclosure">
              Images are saved with this conversation and sent to the model
              provider. The agent does not blur or redact information inside
              images.
            </p>
            <div className="ov-composer-bottom">
              <span className="ov-small ov-muted">
                Optimaval
                <span className="ov-desktop-only">
                  {" "}
                  · Shift+Enter for a new line
                </span>
              </span>
              {chat.running ? (
                <button
                  className="ov-send ov-stop"
                  type="button"
                  onClick={(): void => {
                    void chat.stop();
                  }}
                  aria-label="Stop current run"
                >
                  ■ Stop
                </button>
              ) : (
                <button
                  className="ov-send"
                  type="submit"
                  disabled={
                    (!draft.trim() && !images.length) || locked || imagesPending
                  }
                  aria-label="Send message"
                >
                  {sending ? "Sending…" : "Send"}{" "}
                  <span aria-hidden="true">↑</span>
                </button>
              )}
            </div>
          </form>
          <p className="ov-composer-note">
            Refund actions always wait for your approval. Check important
            details before approving.
          </p>
          <LocationAttribution />
        </div>
      </section>
      {diagnosticsOpen && (
        <>
          <button
            className="ov-diagnostics-shade"
            aria-label="Close diagnostics panel"
            onClick={(): void => setDiagnosticsOpen(false)}
          />
          <OptimavalDiagnostics
            diagnostics={chat.diagnostics}
            running={chat.running}
            onClose={(): void => setDiagnosticsOpen(false)}
          />
        </>
      )}
      {dialog && (
        <ConfirmDialog
          title={
            dialog === "rename"
              ? "Rename conversation"
              : "Delete this conversation?"
          }
          confirmLabel={
            dialog === "rename" ? "Save title" : "Delete conversation"
          }
          destructive={dialog === "delete"}
          busy={mutationBusy}
          onClose={(): void => setDialog(null)}
          onConfirm={(): void => {
            if (dialog !== "rename" || title.trim()) void mutate();
          }}
        >
          {dialog === "rename" ? (
            <label className="ov-field">
              Conversation title
              <input
                maxLength={120}
                value={title}
                onChange={(event): void => setTitle(event.target.value)}
              />
            </label>
          ) : (
            <p>
              This removes the saved chat. Agent long-term memory is managed
              separately on the memory page.
            </p>
          )}
          {mutationError && (
            <p role="alert" className="ov-error">
              {mutationError}
            </p>
          )}
        </ConfirmDialog>
      )}
    </div>
  ); // Keep the conversation, history, and diagnostics visually separate.
} // End chat page.

function MemoryPage(): ReactNode {
  // Expose only canonical account memory with per-type clearing.
  const [data, setData] = useState<MemoryResponse | null>(null); // Empty accounts still render all three category cards.
  const [error, setError] = useState(""); // Keep read and clear failures visible.
  const [clearing, setClearing] = useState<MemoryType | null>(null); // Confirm one complete category at a time.
  const [busy, setBusy] = useState(false); // Prevent repeated clear clicks.
  const load = useCallback(async (signal?: AbortSignal): Promise<void> => {
    try {
      setData(await optimavalApi.memory(signal));
      setError("");
    } catch (failure: unknown) {
      if (!signal?.aborted) setError(errorMessage(failure));
    }
  }, []); // Reads perform no model or embedding calls.
  useEffect(() => {
    const controller = new AbortController();
    const focus = (): void => {
      void load(controller.signal);
    };
    focus();
    window.addEventListener("focus", focus);
    return (): void => {
      controller.abort();
      window.removeEventListener("focus", focus);
    };
  }, [load]); // Refresh safely when returning from a completed chat.
  useEffect(() => {
    if (!data?.pending) return;
    const timer = window.setInterval((): void => {
      void load();
    }, 5000);
    return (): void => window.clearInterval(timer);
  }, [data?.pending, load]); // Poll only while this process reports outstanding reflection.
  const clear = async (): Promise<void> => {
    if (!clearing || busy) return;
    setBusy(true);
    try {
      await optimavalApi.clearMemory(clearing);
      setClearing(null);
      await load();
    } catch (failure: unknown) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }; // Retain both other memory types.
  return (
    <div className="ov-subpage">
      <div className="ov-section-heading">
        <div>
          <p className="ov-eyebrow">PERSONALIZATION, WITH YOU IN CONTROL</p>
          <h2>What Optimaval Remembers</h2>
          <p>
            Three kinds of memory help your assistant learn across your
            conversations.
          </p>
        </div>
        <button
          className="ov-button ov-button-quiet"
          onClick={(): void => {
            void load();
          }}
        >
          ↻ Refresh
        </button>
      </div>
      <div className="ov-memory-explainer">
        <span aria-hidden="true">◈</span>
        <p>
          Memory belongs to your account and is shared across your conversations. Updates can take about{" "}
          {data?.reflection_delay_seconds || 60} seconds after an answer.
        </p>
        <span className={`ov-badge ${data?.pending ? "ov-badge-pending" : ""}`}>
          {data?.pending ? "Update pending" : "Saved memory"}
        </span>
      </div>
      {error && (
        <p role="alert" className="ov-error">
          {error}
        </p>
      )}
      <div className="ov-memory-grid">
        {MEMORY_TYPES.map((type: MemoryType, index: number): ReactNode => {
          const memory: MemoryRecord | undefined = data?.memories.find(
            (item: MemoryRecord): boolean => item.type === type,
          );
          return (
            <section className="ov-memory-card" key={type}>
              <div className="ov-memory-card-top">
                <span className="ov-memory-symbol" aria-hidden="true">
                  {["◉", "◷", "≋"][index]}
                </span>
                <span className="ov-badge">
                  {memory?.entry_count || 0}{" "}
                  {(memory?.entry_count || 0) === 1 ? "entry" : "entries"}
                </span>
              </div>
              <h3>{type.charAt(0).toUpperCase() + type.slice(1)}</h3>
              <p className="ov-memory-subtitle">{MEMORY_LABELS[type]}</p>
              <div className="ov-memory-entries">
                {!data ? (
                  <p role="status" className="ov-muted">
                    Loading saved memory…
                  </p>
                ) : memory?.entry_count ? (
                  Object.entries(memory.entries).map(
                    ([key, value]): ReactNode => (
                      <article key={key}>
                        <h4>{key.replace(/_/g, " ")}</h4>
                        <p>{value}</p>
                      </article>
                    ),
                  )
                ) : (
                  <div className="ov-memory-empty">
                    <span aria-hidden="true">○</span>
                    <p>No {type} memory yet.</p>
                    <small>
                      Keep chatting. Useful information may be saved here.
                    </small>
                  </div>
                )}
              </div>
              <div className="ov-memory-card-bottom">
                <span className="ov-small ov-muted">
                  Updated: {formatTimestamp(memory?.updated_at)}
                </span>
                <button
                  className="ov-clear-memory"
                  disabled={!data || busy}
                  onClick={(): void => setClearing(type)}
                >
                  Clear this memory type
                </button>
              </div>
            </section>
          );
        })}
      </div>
      <p className="ov-subpage-note">
        Clearing a type removes its saved entries and older queued updates. Your
        chat history remains visible; a later chat turn may teach the same
        information again.
      </p>
      {clearing && (
        <ConfirmDialog
          title={`Clear ${clearing} memory?`}
          confirmLabel="Clear memory type"
          destructive
          busy={busy}
          onClose={(): void => setClearing(null)}
          onConfirm={(): void => {
            void clear();
          }}
        >
          <p>
            All saved entries in this type will be removed. The other two memory
            types and your conversation history will stay.
          </p>
          {error && (
            <p role="alert" className="ov-error">
              {error}
            </p>
          )}
        </ConfirmDialog>
      )}
    </div>
  ); // Keep individual entries read only.
} // End memory page.

function DocumentsPage(): ReactNode {
  // Manage only the current seller's uploaded files.
  const [data, setData] = useState<DocumentsResponse | null>(null); // Keep metadata separate from document content.
  const [visibility, setVisibility] = useState<"public" | "private">("private"); // Prefer private uploads by default.
  const [filter, setFilter] = useState("all"); // Filter the seller's own public and private file rows.
  const [file, setFile] = useState<File | null>(null); // Retain selected bytes after a processing failure.
  const [selected, setSelected] = useState<Set<string>>(new Set()); // Coordinate selected deletion without changing ownership.
  const [busy, setBusy] = useState(false); // Prevent repeated upload or delete clicks.
  const [confirm, setConfirm] = useState(false); // Require an explicit selected-file deletion confirmation.
  const [error, setError] = useState(""); // Report partial selected deletion and indexing failures.
  const [notice, setNotice] = useState(""); // Give clear completion feedback.
  const fileInput = useRef<HTMLInputElement>(null); // Reset the native picker only after successful upload.
  const load = useCallback(async (signal?: AbortSignal): Promise<void> => {
    try {
      setData(await optimavalApi.documents(signal));
    } catch (failure: unknown) {
      if (!signal?.aborted) setError(errorMessage(failure));
    }
  }, []); // Never request file contents.
  useEffect(() => {
    const controller = new AbortController();
    const focus = (): void => {
      void load(controller.signal);
    };
    focus();
    window.addEventListener("focus", focus);
    return (): void => {
      controller.abort();
      window.removeEventListener("focus", focus);
    };
  }, [load]); // Refresh on page entry and focus.
  useEffect(() => {
    if (
      !busy &&
      !data?.documents.some(
        (document: UploadedDocument): boolean =>
          document.status === "ingesting",
      )
    )
      return;
    const timer = window.setInterval((): void => {
      void load();
    }, 5000);
    return (): void => window.clearInterval(timer);
  }, [busy, data?.documents, load]); // Show truthful processing statuses while this page is open.
  const upload = async (event: FormEvent): Promise<void> => {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await optimavalApi.upload(file, visibility);
      setNotice(
        result.reused
          ? "This identical document was already indexed. No duplicate was created."
          : "Document uploaded and ready for agent search.",
      );
      setFile(null);
      if (fileInput.current) fileInput.current.value = "";
      await load();
    } catch (failure: unknown) {
      setError(errorMessage(failure));
      await load();
    } finally {
      setBusy(false);
    }
  }; // Preserve the chosen file and visibility on failure.
  const remove = async (): Promise<void> => {
    if (busy || !selected.size) return;
    setBusy(true);
    setError("");
    const failed = new Set<string>();
    for (const id of selected) {
      try {
        await optimavalApi.deleteDocument(id);
      } catch {
        failed.add(id);
      }
    }
    setSelected(failed);
    setConfirm(false);
    await load();
    setBusy(false);
    setNotice(
      failed.size
        ? "Some files could not be deleted. Their selections are retained; refresh before trying again."
        : "Selected documents and their search data were deleted.",
    );
  }; // Report each batch's outcome without automatic retries.
  const rows: UploadedDocument[] = (data?.documents || []).filter(
    (document: UploadedDocument): boolean =>
      filter === "all" || document.visibility === filter,
  ); // Keep filtering local to the seller-owned metadata list.
  return (
    <div className="ov-subpage">
      <div className="ov-section-heading">
        <div>
          <p className="ov-eyebrow">GIVE YOUR AGENT THE RIGHT CONTEXT</p>
          <h2>Your Uploaded Documents</h2>
          <p>Manage the files Optimaval can search for your store.</p>
        </div>
        <button
          className="ov-button ov-button-quiet"
          onClick={(): void => {
            void load();
          }}
        >
          ↻ Refresh
        </button>
      </div>
      <form
        className="ov-upload-card"
        onSubmit={(event: FormEvent): void => {
          void upload(event);
        }}
      >
        <div className="ov-upload-intro">
          <span className="ov-upload-symbol" aria-hidden="true">
            ↑
          </span>
          <div>
            <h3>Add a document</h3>
            <p>PDF, Markdown, or text · up to 5 MiB · 50 PDF pages</p>
          </div>
        </div>
        <label className="ov-file-picker">
          Choose file
          <input
            ref={fileInput}
            type="file"
            accept=".pdf,.md,.txt"
            aria-label="Document file"
            onChange={(event): void => setFile(event.target.files?.[0] || null)}
            disabled={busy}
          />
          <span>{file?.name || "No file selected"}</span>
        </label>
        <div className="ov-upload-controls">
          <label className="ov-field">
            Visibility
            <select
              value={visibility}
              onChange={(event): void =>
                setVisibility(event.target.value as "public" | "private")
              }
              disabled={busy}
            >
              <option value="private">
                Private — only your seller account
              </option>
              <option value="public">Public — all authenticated users</option>
            </select>
          </label>
          <button
            className="ov-button ov-button-primary"
            disabled={!file || busy}
            type="submit"
          >
            {busy ? "Processing…" : "Upload document"}
          </button>
        </div>
        <p className="ov-small ov-muted">
          {visibility === "private"
            ? "Private passages are searchable only by your signed-in seller account."
            : "Public passages are searchable by authenticated customers and sellers."}{" "}
          File details and searchable text are stored; original-file downloads
          are not available.
        </p>
      </form>
      {error && (
        <p role="alert" className="ov-error">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="ov-notice">
          {notice}
        </p>
      )}
      <div className="ov-document-toolbar">
        <div
          className="ov-filter-tabs"
          role="group"
          aria-label="Document visibility filter"
        >
          {["all", "public", "private"].map(
            (value: string): ReactNode => (
              <button
                key={value}
                aria-pressed={filter === value}
                className={filter === value ? "ov-filter-active" : ""}
                onClick={(): void => setFilter(value)}
              >
                {value.charAt(0).toUpperCase() + value.slice(1)}
              </button>
            ),
          )}
        </div>
        <button
          className="ov-button ov-button-danger-outline"
          disabled={!selected.size || busy}
          onClick={(): void => setConfirm(true)}
        >
          Delete selected{selected.size ? ` (${selected.size})` : ""}
        </button>
      </div>
      <div className="ov-document-list">
        {!data ? (
          <p role="status" className="ov-loading ov-muted">
            Loading your files…
          </p>
        ) : !rows.length ? (
          <div className="ov-document-empty">
            <span aria-hidden="true">▤</span>
            <h3>No documents here yet</h3>
            <p>
              Upload a store policy or another useful reference to make it
              searchable in chat.
            </p>
          </div>
        ) : (
          rows.map(
            (document: UploadedDocument): ReactNode => (
              <article className="ov-document-row" key={document.document_id}>
                <input
                  type="checkbox"
                  aria-label={`Select ${document.filename}`}
                  checked={selected.has(document.document_id)}
                  disabled={busy}
                  onChange={(event): void =>
                    setSelected((current: Set<string>): Set<string> => {
                      const next = new Set(current);
                      if (event.target.checked) next.add(document.document_id);
                      else next.delete(document.document_id);
                      return next;
                    })
                  }
                />
                <span className="ov-file-icon" aria-hidden="true">
                  ▤
                </span>
                <div className="ov-document-name">
                  <h3>{document.filename}</h3>
                  <p>
                    {document.size_bytes === null
                      ? "Size unavailable"
                      : document.size_bytes < 1024
                        ? `${document.size_bytes} bytes`
                        : `${(document.size_bytes / 1024).toFixed(1)} KiB`}{" "}
                    · {document.chunk_count}{" "}
                    {document.chunk_count === 1 ? "chunk" : "chunks"} ·{" "}
                    {formatTimestamp(document.created_at)}
                  </p>
                  {document.error && (
                    <p className="ov-error">{document.error}</p>
                  )}
                </div>
                <span className="ov-badge">{document.visibility}</span>
                <span
                  className={`ov-document-status ov-document-status-${document.status}`}
                >
                  {document.status === "active"
                    ? "Ready for search"
                    : document.status}
                </span>
              </article>
            ),
          )
        )}
      </div>
      <p className="ov-subpage-note">
        Only files uploaded by your seller account appear here. Agent search may
        also use shared and other sellers’ public documents.
      </p>
      {confirm && (
        <ConfirmDialog
          title={`Delete ${selected.size} selected document${selected.size === 1 ? "" : "s"}?`}
          confirmLabel="Delete selected documents"
          destructive
          busy={busy}
          onClose={(): void => setConfirm(false)}
          onConfirm={(): void => {
            void remove();
          }}
        >
          <p>
            These files and their searchable text will be removed. The agent
            will no longer retrieve them in future searches.
          </p>
        </ConfirmDialog>
      )}
    </div>
  ); // Keep file contents outside document management.
} // End seller document page.

function OptimavalWorkspace(): ReactNode {
  // Share navigation and the workspace identity across all subpages.
  const { account } = useStore(); // Gate document management with current database-backed role.
  const location = useLocation(); // Select the mounted subpage.
  const documents: boolean = location.pathname.startsWith(
    "/optimaval/documents",
  ); // Avoid relying on a client role switch.
  const memory: boolean = location.pathname.startsWith("/optimaval/memory"); // Keep the exact requested subpage label.
  return (
    <main
      className={`optimaval-shell ${!documents && !memory ? "optimaval-chat-shell" : ""}`}
    >
      <div className="ov-workspace-heading">
        <div className="ov-brand">
          <OptimavalMark small />
          <div>
            <h1>Optimaval</h1>
          </div>
        </div>
        <nav className="ov-workspace-tabs" aria-label="Optimaval subpages">
          <NavLink to="/optimaval/chat">Chat</NavLink>
          <NavLink to="/optimaval/memory">Agent Memory</NavLink>
          {account?.role === "seller" && (
            <NavLink to="/optimaval/documents">Uploaded Documents</NavLink>
          )}
        </nav>
      </div>
      {documents ? (
        account?.role === "seller" ? (
          <DocumentsPage />
        ) : (
          <div className="ov-subpage">
            <h2>Seller Documents</h2>
            <p>This page is available to seller accounts.</p>
          </div>
        )
      ) : memory ? (
        <MemoryPage />
      ) : (
        <ChatPage />
      )}
    </main>
  ); // Keep customer document navigation absent.
} // End authenticated workspace.

export function OptimavalPage({
  compact = false,
}: {
  compact?: boolean;
}): ReactNode {
  // Reuse existing account restoration before showing private data.
  const { account, authLoading, openAuthModal } = useStore(); // Never trust a browser-supplied role or identifier.
  if (authLoading)
    return (
      <main className={`ov-sign-in ${compact ? "ov-sign-in-compact" : ""}`}>
        <OptimavalMark />
        <p role="status">Opening your workspace…</p>
      </main>
    ); // Wait for the verified account.
  if (!account)
    return (
      <main className={`ov-sign-in ${compact ? "ov-sign-in-compact" : ""}`}>
        <OptimavalMark />
        <p className="ov-eyebrow">STYLES WITH AI</p>
        <h1>Welcome to Optimaval</h1>
        <p>Customer services, styling and beyond that!</p>
        <div className="ov-welcome-actions">
          <button
            className="ov-button ov-button-primary"
            onClick={(): void =>
              openAuthModal({ tab: "login", source: "chat" })
            }
          >
            Log in
          </button>
          <button
            className="ov-button ov-button-primary"
            onClick={(): void =>
              openAuthModal({ tab: "register", source: "chat" })
            }
          >
            Sign up
          </button>
        </div>
      </main>
    ); // Preserve the storefront's established login flow.
  if (compact) return <ChatPage compact />; // Use the same account-scoped session in the side column.
  return <OptimavalWorkspace key={account.account_id} />; // Reset all private feature state when the account changes.
} // End Optimaval entry point.
