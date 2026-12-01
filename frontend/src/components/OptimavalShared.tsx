import { useEffect, useRef, type ReactNode, type RefObject } from "react"; // Share accessible controls across Optimaval subpages.

export function useDrawerFocus(
  open: boolean,
  maximumWidth: number,
  onClose: () => void,
): RefObject<HTMLElement | null> {
  // Make responsive drawers usable with a keyboard.
  const panel = useRef<HTMLElement>(null); // Focus only the currently visible drawer.
  const close = useRef(onClose);
  close.current = onClose; // Avoid resetting focus when polling rerenders the page.
  useEffect(() => {
    // Desktop side panels keep ordinary page navigation.
    if (!open || !window.matchMedia(`(max-width: ${maximumWidth}px)`).matches)
      return; // Trap focus only while a mobile or narrow-screen drawer is open.
    const previous = document.activeElement as HTMLElement | null; // Restore the initiating button after closing.
    const controls = (): HTMLElement[] =>
      Array.from(
        panel.current?.querySelectorAll<HTMLElement>(
          "button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),a[href]",
        ) || [],
      ).filter(
        (element: HTMLElement): boolean => element.getClientRects().length > 0,
      ); // Include visible interactive controls only.
    const key = (event: KeyboardEvent): void => {
      // Keep the drawer's keyboard behavior predictable.
      if (Array.from(document.querySelectorAll('[role="dialog"][aria-modal="true"]')).some((element): boolean => element !== panel.current)) return; // Let a higher confirmation or account dialog own keyboard focus.
      if (event.key === "Escape") {
        event.preventDefault();
        close.current();
        return;
      } // Close without activating a business action.
      if (event.key !== "Tab") return; // Preserve normal typing and scrolling keys.
      const items: HTMLElement[] = controls();
      const first = items[0];
      const last = items[items.length - 1]; // Recompute after live content changes.
      if (
        event.shiftKey &&
        (document.activeElement === first ||
          document.activeElement === panel.current)
      ) {
        event.preventDefault();
        last?.focus();
      } // Wrap backward navigation inside the drawer.
      else if (
        !event.shiftKey &&
        (document.activeElement === last ||
          !panel.current?.contains(document.activeElement))
      ) {
        event.preventDefault();
        first?.focus();
      } // Keep forward navigation in the visible panel.
    }; // End keyboard handling.
    (controls()[0] || panel.current)?.focus();
    document.addEventListener("keydown", key); // Start at the close control and expose visible focus.
    return (): void => {
      document.removeEventListener("keydown", key);
      previous?.focus();
    }; // Release the owned listener and restore focus.
  }, [open, maximumWidth]); // Keep the effect independent of changing diagnostic data.
  return panel; // Attach the ref to the drawer's existing semantic surface.
} // End responsive drawer focus behavior.

export function OptimavalMark({
  small = false,
}: {
  small?: boolean;
}): ReactNode {
  // Use a lightweight native mark that matches the storefront palette.
  return (
    <span
      className={`ov-mark ${small ? "ov-mark-small" : ""}`}
      aria-hidden="true"
    >
      <svg viewBox="0 0 32 32" fill="none">
        <path
          d="M16 3 19.8 12.2 29 16l-9.2 3.8L16 29l-3.8-9.2L3 16l9.2-3.8L16 3Z"
          stroke="currentColor"
          strokeWidth="1.7"
        />
        <path d="M16 10v12M10 16h12" stroke="currentColor" strokeWidth="1.4" />
      </svg>
    </span>
  ); // Keep the visual independent of raster assets and theme filters.
} // End brand mark.

export function ConfirmDialog({
  title,
  children,
  confirmLabel = "Confirm",
  busy = false,
  onConfirm,
  onClose,
  destructive = false,
}: {
  title: string;
  children: ReactNode;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
  destructive?: boolean;
}): ReactNode {
  // Reuse one focus-trapped confirmation surface.
  const dialog = useRef<HTMLElement>(null); // Keep keyboard navigation inside the active dialog.
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.focus();
    return (): void => previous?.focus();
  }, []); // Restore focus to the initiating control.
  return (
    <div
      className="ov-modal-backdrop"
      onMouseDown={(event): void => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <section
        ref={dialog}
        role="dialog"
        aria-modal="true"
        aria-labelledby="ov-dialog-title"
        tabIndex={-1}
        className="ov-modal"
        onKeyDown={(event): void => {
          if (event.key === "Escape" && !busy) onClose();
          if (event.key === "Tab") {
            const controls = Array.from(
              dialog.current?.querySelectorAll<HTMLElement>(
                "button:not(:disabled),input:not(:disabled),textarea:not(:disabled),select:not(:disabled),a[href]",
              ) || [],
            );
            const first = controls[0];
            const last = controls[controls.length - 1];
            if (
              event.shiftKey &&
              (document.activeElement === first ||
                document.activeElement === dialog.current)
            ) {
              event.preventDefault();
              last?.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
              event.preventDefault();
              first?.focus();
            }
          }
        }}
      >
        <div className="ov-modal-heading">
          <h2 id="ov-dialog-title">{title}</h2>
          <button
            className="ov-icon-button"
            type="button"
            onClick={onClose}
            disabled={busy}
            aria-label="Close dialog"
          >
            ×
          </button>
        </div>
        <div className="ov-modal-content">{children}</div>
        <div className="ov-modal-actions">
          <button
            className="ov-button ov-button-quiet"
            type="button"
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            className={`ov-button ${destructive ? "ov-button-danger" : "ov-button-primary"}`}
            type="button"
            disabled={busy}
            onClick={onConfirm}
          >
            {busy ? "Working…" : confirmLabel}
          </button>
        </div>
      </section>
    </div>
  ); // Keep destructive actions explicit and disable duplicate clicks.
} // End shared dialog.

export function formatTimestamp(value: string | null | undefined): string {
  // Display timestamps in the user's browser timezone.
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "No saved update yet"; // Preserve missing timestamps honestly.
} // End timestamp formatting.

export function errorMessage(error: unknown): string {
  // Keep application failures readable and typed.
  return error instanceof Error
    ? error.message
    : "The request could not be completed. Please try again."; // Backend messages are already sanitized.
} // End error formatting.
