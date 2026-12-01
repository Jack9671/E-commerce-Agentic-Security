import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
} from "react"; // Share pointer and keyboard resizing.

export function clampWidth(
  value: number,
  minimum: number,
  maximum: number,
): number {
  // Reject invalid saved preferences.
  return Math.min(
    Math.max(Number.isFinite(value) ? value : minimum, minimum),
    Math.max(minimum, maximum),
  ); // Keep both columns usable.
} // End width clamping.

export function useResizableWidth(
  key: string,
  initial: number,
  minimum: number,
  maximum: number,
  direction: 1 | -1 = 1,
) {
  // Own one non-private layout preference.
  const [preferred, setPreferred] = useState<number>((): number => {
    try {
      const saved: string | null = localStorage.getItem(key);
      return saved === null ? initial : Number(saved);
    } catch {
      return initial;
    }
  }); // Tolerate unavailable browser storage.
  const drag = useRef<{ x: number; width: number } | null>(null); // Bind moves to the initial pointer position.
  const width: number = clampWidth(
    Number.isFinite(preferred) ? preferred : initial,
    minimum,
    maximum,
  ); // Re-clamp after viewport changes.
  const setWidth = (value: number): void => {
    const next: number = clampWidth(value, minimum, maximum);
    setPreferred(next);
    try {
      localStorage.setItem(key, String(next));
    } catch {
      /* Layout remains usable without storage. */
    }
  }; // Save only numeric dimensions.
  useEffect((): void => {
    if (Number.isFinite(preferred)) return;
    setPreferred(initial);
  }, [preferred, initial]); // Repair malformed saved dimensions.
  const onPointerDown = (event: PointerEvent<HTMLDivElement>): void => {
    if (event.button !== 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, width };
  }; // Capture mouse, pen, or touch dragging.
  const onPointerMove = (event: PointerEvent<HTMLDivElement>): void => {
    if (drag.current)
      setWidth(
        drag.current.width + direction * (event.clientX - drag.current.x),
      );
  }; // Adjust one divider without moving the page.
  const onPointerUp = (): void => {
    drag.current = null;
  }; // Release the current gesture.
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>): void => {
    const amount: number = event.shiftKey ? 40 : 16;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      setWidth(
        width + (event.key === "ArrowRight" ? amount : -amount) * direction,
      );
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      setWidth(event.key === "Home" ? minimum : maximum);
    }
  }; // Support precise resizing without a pointer.
  return {
    width,
    separator: {
      role: "separator",
      tabIndex: 0,
      "aria-orientation": "vertical" as const,
      "aria-valuemin": minimum,
      "aria-valuemax": Math.max(minimum, maximum),
      "aria-valuenow": Math.round(width),
      onPointerDown,
      onPointerMove,
      onPointerUp,
      onPointerCancel: onPointerUp,
      onKeyDown,
    },
  }; // Let callers provide a descriptive accessible name.
} // End shared divider behavior.
