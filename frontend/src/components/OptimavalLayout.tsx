import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from "react"; // Keep the storefront usable beside chat.
import { Link, useLocation } from "react-router-dom"; // Open the full workspace without changing conversation identity.
import { useOptimaval } from "../context/OptimavalContext"; // Share one Secure chat session.
import { useResizableWidth } from "../hooks/useResizableWidth"; // Support pointer and keyboard column sizing.
import { OptimavalMark, useDrawerFocus } from "./OptimavalShared"; // Reuse the brand and accessible mobile drawer behavior.
import "../optimaval.css"; // Style the launcher before the chat page is loaded.

const SideChat = lazy(async () => ({
  default: (await import("../pages/OptimavalPage")).OptimavalPage,
})); // Keep the native workspace out of the initial storefront code.
const SIZE: number = 56; // Keep the launcher a comfortable touch target.
const POSITION_KEY: string = "cd_optimaval_launcher_position_v1"; // Store only a non-private layout preference.
type Position = { x: number; y: number }; // Express the launcher position in viewport pixels.
function clampPosition(value: Position): Position {
  return {
    x: Math.min(
      Math.max(16, value.x),
      Math.max(16, window.innerWidth - SIZE - 16),
    ),
    y: Math.min(
      Math.max(16, value.y),
      Math.max(16, window.innerHeight - SIZE - 16),
    ),
  };
} // Keep the whole button on screen.
function initialPosition(): Position {
  try {
    const saved: Position | null = JSON.parse(
      localStorage.getItem(POSITION_KEY) || "null",
    ) as Position | null;
    if (saved && Number.isFinite(saved.x) && Number.isFinite(saved.y))
      return clampPosition({
        x: saved.x * (window.innerWidth - SIZE),
        y: saved.y * (window.innerHeight - SIZE),
      });
  } catch {
    /* Use the normal bottom-right starting position. */
  }
  return clampPosition({
    x: window.innerWidth - SIZE - 24,
    y: window.innerHeight - SIZE - 24,
  });
} // Restore a position across viewport sizes.

export function OptimavalLayout({
  children,
}: {
  children: ReactNode;
}): ReactNode {
  // Own the two-column site layout and movable launcher.
  const { open, openPanel, closePanel, threadId } = useOptimaval(); // Closing presentation must not cancel accepted backend work.
  const route = useLocation(); // Keep the launcher absent on the full Optimaval workspace.
  const fullPage: boolean = route.pathname.startsWith("/optimaval"); // Avoid duplicate chat surfaces.
  const visible: boolean = open && !fullPage; // Keep the sidebar available across ordinary storefront navigation.
  const [viewport, setViewport] = useState<number>(window.innerWidth); // Switch to an overlay below 1024 pixels.
  const right = useResizableWidth(
    "cd_optimaval_side_width_v1",
    420,
    360,
    Math.min(
      720,
      Math.min(viewport, document.documentElement.clientWidth) - 648,
    ),
    -1,
  ); // Retain 640 pixels for the storefront and eight for the divider.
  const [position, setPosition] = useState<Position>(initialPosition); // Place the launcher relative to the viewport.
  const launcher = useRef<HTMLButtonElement>(null); // Restore keyboard focus after closing chat.
  const positionRef = useRef<Position>(position);
  positionRef.current = position; // Read the latest position inside resize listeners.
  const drag = useRef<{
    x: number;
    y: number;
    position: Position;
    moved: boolean;
  } | null>(null); // Distinguish dragging from a normal click.
  const suppressClick = useRef<boolean>(false); // Releasing a drag must not open the panel.
  const panel = useDrawerFocus(visible, 1023, closePanel); // Trap focus only for the mobile overlay.
  useEffect(() => {
    if (!visible || viewport >= 1024) return;
    const previousOverflow: string = document.documentElement.style.overflow; // Preserve the storefront's original scrolling preference.
    document.documentElement.style.overflow = "hidden"; // Let the overlay cover the viewport without a background scrollbar.
    return (): void => {
      document.documentElement.style.overflow = previousOverflow;
    }; // Restore scrolling when the overlay closes.
  }, [visible, viewport]); // Keep the compact mobile composer inside the visible page.
  useEffect(() => {
    const resize = (): void => {
      setViewport(window.innerWidth);
      setPosition(clampPosition(positionRef.current));
    };
    window.addEventListener("resize", resize);
    return (): void => window.removeEventListener("resize", resize);
  }, []); // Re-clamp both layout controls after resizing.
  useEffect(() => {
    if (!visible) return;
    const key = (event: KeyboardEvent): void => {
      if (
        event.key === "Escape" &&
        !document.querySelector('[aria-modal="true"]')
      )
        closePanel();
    };
    window.addEventListener("keydown", key);
    return (): void => window.removeEventListener("keydown", key);
  }, [visible, closePanel]); // Support closing the desktop side column with Escape too.
  const startDrag = (event: PointerEvent<HTMLButtonElement>): void => {
    if (event.button !== 0) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = {
      x: event.clientX,
      y: event.clientY,
      position,
      moved: false,
    };
  }; // Capture touch, mouse, and pen gestures.
  const moveDrag = (event: PointerEvent<HTMLButtonElement>): void => {
    const start = drag.current;
    if (!start) return;
    const dx: number = event.clientX - start.x;
    const dy: number = event.clientY - start.y;
    if (Math.hypot(dx, dy) >= 6) start.moved = true;
    if (start.moved)
      setPosition(
        clampPosition({ x: start.position.x + dx, y: start.position.y + dy }),
      );
  }; // Keep small hand movements as clicks.
  const finishDrag = (): void => {
    if (!drag.current) return;
    suppressClick.current = drag.current.moved;
    if (drag.current.moved) {
      const current: Position = positionRef.current;
      try {
        localStorage.setItem(
          POSITION_KEY,
          JSON.stringify({
            x: current.x / Math.max(1, window.innerWidth - SIZE),
            y: current.y / Math.max(1, window.innerHeight - SIZE),
          }),
        );
      } catch {
        /* Dragging still works without browser storage. */
      }
    }
    drag.current = null;
  }; // Save the final position only after a real drag.
  const close = (): void => {
    closePanel();
    window.setTimeout((): void => launcher.current?.focus(), 0);
  }; // Return focus to the launching control.
  return (
    <div
      className={`ov-site-layout ${visible ? "ov-side-open" : ""}`}
      style={{ "--ov-side-width": `${right.width}px` } as CSSProperties}
    >
      <div className="ov-storefront-column">{children}</div>
      {visible && (
        <>
          <div
            {...right.separator}
            aria-label="Resize storefront and chat"
            className="ov-resize-divider ov-site-divider"
          />
          <aside
            ref={panel}
            tabIndex={-1}
            role={viewport < 1024 ? "dialog" : "complementary"}
            aria-modal={viewport < 1024 ? true : undefined}
            aria-label="Optimaval side chat"
            className="ov-side-panel"
          >
            <div className="ov-side-heading">
              <div className="ov-side-brand">
                <OptimavalMark small />
                <h2>Optimaval</h2>
              </div>
              <Link
                to={
                  threadId ? `/optimaval/chat/${threadId}` : "/optimaval/chat"
                }
                onClick={closePanel}
              >
                Open full Optimaval
              </Link>
              <button
                className="ov-icon-button"
                aria-label="Close Optimaval chat"
                title="Close chat"
                onClick={close}
              >
                ×
              </button>
            </div>
            <Suspense
              fallback={
                <p role="status" className="ov-loading">
                  Opening Optimaval…
                </p>
              }
            >
              <SideChat compact />
            </Suspense>
          </aside>
        </>
      )}
      {!visible && !fullPage && (
        <button
          ref={launcher}
          className="ov-floating-button"
          aria-label="Open Optimaval chat"
          title="Optimaval — drag to move"
          style={{ left: position.x, top: position.y }}
          onPointerDown={startDrag}
          onPointerMove={moveDrag}
          onPointerUp={finishDrag}
          onPointerCancel={(): void => {
            drag.current = null;
            suppressClick.current = false;
          }}
          onClick={(event): void => {
            if (suppressClick.current && event.detail !== 0) {
              suppressClick.current = false;
              return;
            }
            suppressClick.current = false;
            openPanel();
          }}
        >
          <OptimavalMark small />
        </button>
      )}
    </div>
  ); // Keep only one visible chat surface while the shared controller stays mounted.
} // End resizable storefront and chat layout.
