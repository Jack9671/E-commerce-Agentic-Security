import type { ReactNode } from "react"; // Keep feedback reusable without changing page styling.

export function ActionNotice({ busy, error }: { busy: boolean; error: string }): ReactNode { // Separate pending work from a failure.
  return <>{busy && <p role="status" className="my-3 text-sm text-[var(--brand-ink)]">Submitting...</p>}{error && <p role="alert" className="my-3 rounded-lg bg-[var(--danger-surface)] p-3 text-sm text-[var(--danger)]">{error}</p>}</>; // Keep submitted values visible on failure.
} // End action feedback.
