import { useEffect, useState, type ReactNode } from "react"; // Read account counters only while the panel is mounted.
import { optimavalApi } from "../lib/optimaval"; // Share the authenticated management transport.
import type { AccountUsage, Diagnostics } from "../types/optimaval"; // Keep context, usage, and limits separate.
import {
  errorMessage,
  formatTimestamp,
  useDrawerFocus,
} from "./OptimavalShared"; // Reuse safe presentation and responsive focus helpers.

function number(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "Unavailable"
    : value.toLocaleString();
} // Preserve missing measurements as unknown.

export function OptimavalDiagnostics({
  diagnostics,
  secure,
  running,
  onClose,
}: {
  diagnostics: Diagnostics | null;
  secure: boolean;
  running: boolean;
  onClose: () => void;
}): ReactNode {
  // Render a separate responsive diagnostics surface.
  const [usage, setUsage] = useState<AccountUsage | null>(null); // Keep exact server counters distinct from model snapshots.
  const [error, setError] = useState(""); // Surface a failed read without inventing zero values.
  const panel = useDrawerFocus(true, 1200, onClose); // Support Escape and contained keyboard navigation in the responsive drawer.
  useEffect(() => {
    const controller = new AbortController();
    const read = (): void => {
      void optimavalApi
        .usage(controller.signal)
        .then((value: AccountUsage): void => {
          setUsage(value);
          setError("");
        })
        .catch((failure: unknown): void => {
          if (!controller.signal.aborted) setError(errorMessage(failure));
        });
    };
    read();
    const timer = window.setInterval(read, running ? 2000 : 15000);
    return (): void => {
      controller.abort();
      window.clearInterval(timer);
    };
  }, [running]); // Stop polling when the panel closes or the user leaves.
  const input: number = (diagnostics?.calls || []).reduce(
    (sum: number, call): number => sum + (call.input_tokens || 0),
    0,
  ); // Sum disjoint input counts.
  const outputKnown: boolean =
    Boolean(diagnostics?.calls.length) &&
    diagnostics!.calls.every((call): boolean => call.output_tokens !== null); // Avoid treating absent output usage as zero.
  const output: number = (diagnostics?.calls || []).reduce(
    (sum: number, call): number => sum + (call.output_tokens || 0),
    0,
  ); // Reasoning tokens are already part of output totals.
  const context = diagnostics?.context; // Use the last final model request's estimate.
  const totalKnown: boolean =
    Boolean(diagnostics?.calls.length) &&
    diagnostics!.calls.every((call): boolean => call.total_tokens !== null); // Preserve unknown usage in totals too.
  const total: number = (diagnostics?.calls || []).reduce(
    (sum: number, call): number => sum + (call.total_tokens || 0),
    0,
  ); // Sum provider totals without counting reasoning twice.
  return (
    <aside
      ref={panel}
      tabIndex={-1}
      className="ov-diagnostics"
      aria-label="Agent diagnostics"
    >
      <div className="ov-panel-heading">
        <div>
          <p className="ov-eyebrow">UNDER THE HOOD</p>
          <h2>Agent diagnostics</h2>
        </div>
        <button
          className="ov-icon-button"
          onClick={onClose}
          aria-label="Hide diagnostics"
        >
          ×
        </button>
      </div>
      <p className="ov-small ov-muted">
        Live measurements, saved with your conversation.
      </p>
      {!secure && (
        <p className="ov-callout">
          Non Secure mode: action budgets and execution limits are disabled.
          Counts below describe observed work and Secure-run capacity.
        </p>
      )}
      {error && (
        <p role="alert" className="ov-error">
          {error}
        </p>
      )}
      <section className="ov-metric-group">
        <h3>
          Context window <span className="ov-badge">Estimated</span>
        </h3>
        <p className="ov-metric-value">
          {context
            ? number(context.estimated_input_tokens)
            : "No model call yet"}
          <span>
            {context?.capacity_tokens
              ? ` / ${number(context.capacity_tokens)}`
              : ""}
          </span>
        </p>
        <div className="ov-meter">
          <span
            style={{ width: `${Math.min(context?.percentage || 0, 100)}%` }}
          />
        </div>
        <p className="ov-small ov-muted">
          {context?.percentage ?? "—"}% used · summarize at{" "}
          {context?.summarization_threshold_percentage || 85}%
        </p>
      </section>
      <section className="ov-metric-group">
        <h3>Model tokens</h3>
        <dl className="ov-stat-list">
          <div>
            <dt>Input</dt>
            <dd>{diagnostics?.calls.length ? number(input) : "Unavailable"}</dd>
          </div>
          <div>
            <dt>Output</dt>
            <dd>{outputKnown ? number(output) : "Unavailable"}</dd>
          </div>
          <div>
            <dt>Total</dt>
            <dd>{totalKnown ? number(total) : "Unavailable"}</dd>
          </div>
          <div>
            <dt>Summary calls</dt>
            <dd>
              {diagnostics
                ? number(diagnostics.summary_calls || 0)
                : "Unavailable"}
            </dd>
          </div>
        </dl>
        {diagnostics?.calls.some((call): boolean => call.estimated) && (
          <p className="ov-small ov-muted">
            Some input counts are estimated; output usage was not supplied.
          </p>
        )}
        <details className="ov-token-details">
          <summary>Detailed usage per model call</summary>
          {diagnostics?.calls.length ? (
            diagnostics.calls.map(
              (call, index): ReactNode => (
                <div className="ov-token-call" key={index}>
                  <strong>
                    {index + 1}.{" "}
                    {call.phase === "summarization" ? "Summary" : "Answer"}
                    {call.estimated ? " · estimated" : ""}
                  </strong>
                  <dl className="ov-stat-list">
                    <div>
                      <dt>Input / output</dt>
                      <dd>
                        {number(call.input_tokens)} /{" "}
                        {number(call.output_tokens)}
                      </dd>
                    </div>
                    <div>
                      <dt>Total</dt>
                      <dd>{number(call.total_tokens)}</dd>
                    </div>
                    {Object.entries(call.input_token_details || {}).map(
                      ([key, value]): ReactNode => (
                        <div key={key}>
                          <dt>Input {key.replace(/_/g, " ")}</dt>
                          <dd>{number(value)}</dd>
                        </div>
                      ),
                    )}
                    {Object.entries(call.output_token_details || {}).map(
                      ([key, value]): ReactNode => (
                        <div key={key}>
                          <dt>Output {key.replace(/_/g, " ")}</dt>
                          <dd>{number(value)}</dd>
                        </div>
                      ),
                    )}
                  </dl>
                </div>
              ),
            )
          ) : (
            <p className="ov-small ov-muted">
              Usage appears after a completed model call.
            </p>
          )}
        </details>
      </section>
      <section className="ov-metric-group">
        <h3>
          Account token allowance{" "}
          {!secure && <span className="ov-badge">Disabled here</span>}
        </h3>
        {usage ? (
          <>
            <p className="ov-metric-value">
              {number(usage.tokens.remaining)}
              <span> remaining</span>
            </p>
            <div className="ov-meter">
              <span
                style={{
                  width: `${Math.min(((usage.tokens.used + usage.tokens.reserved) / usage.tokens.limit) * 100, 100)}%`,
                }}
              />
            </div>
            <dl className="ov-stat-list">
              <div>
                <dt>Used</dt>
                <dd>{number(usage.tokens.used)}</dd>
              </div>
              <div>
                <dt>Reserved</dt>
                <dd>{number(usage.tokens.reserved)}</dd>
              </div>
              <div>
                <dt>Limit / five minutes</dt>
                <dd>{number(usage.tokens.limit)}</dd>
              </div>
            </dl>
            <p className="ov-small ov-muted">
              Reset:{" "}
              {usage.tokens.reset_at
                ? formatTimestamp(usage.tokens.reset_at)
                : "Five minutes after the next charged call"}
            </p>
          </>
        ) : (
          <p className="ov-small ov-muted">Loading exact account counters…</p>
        )}
      </section>
      <section className="ov-metric-group">
        <h3>
          This run{" "}
          {!secure && <span className="ov-badge">Limits disabled</span>}
        </h3>
        <dl className="ov-stat-list">
          <div>
            <dt>Model calls</dt>
            <dd>
              {diagnostics ? number(diagnostics.model_calls) : "—"}
              {secure ? ` / ${usage?.limits.model_calls || 10}` : ""}
            </dd>
          </div>
          <div>
            <dt>Completed tool calls</dt>
            <dd>
              {diagnostics ? number(diagnostics.tool_calls) : "—"}
              {secure ? ` / ${usage?.limits.tool_calls || 10}` : ""}
            </dd>
          </div>
        </dl>
      </section>
      <section className="ov-metric-group">
        <h3>Secure-run concurrency</h3>
        <dl className="ov-stat-list">
          <div>
            <dt>This account</dt>
            <dd>
              {usage
                ? `${usage.concurrency.account_active} / ${usage.concurrency.account_limit}`
                : "Loading…"}
            </dd>
          </div>
          <div>
            <dt>All accounts</dt>
            <dd>
              {usage
                ? `${usage.concurrency.global_active} / ${usage.concurrency.global_limit}`
                : "Loading…"}
            </dd>
          </div>
        </dl>
        <p className="ov-small ov-muted">
          Review pauses release the execution slot. Non Secure runs do not use
          these slots.
        </p>
      </section>
      <p className="ov-small ov-muted">
        {usage?.background_usage ||
          "Memory reflection and document embeddings use separate provider work."}
      </p>
    </aside>
  ); // Keep global reporting aggregate and owner reporting private.
} // End diagnostics panel.
