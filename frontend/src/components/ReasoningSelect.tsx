import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react"; // Keep the menu accessible without native popup indentation.
import type { ThinkingMode } from "../types/optimaval"; // Preserve the existing backend values.

const MODES: ThinkingMode[] = ["off", "low", "high", "max"]; // Keep the four supported reasoning levels.
const label = (value: ThinkingMode): string => value.charAt(0).toUpperCase() + value.slice(1); // Display ordinary title case.

export function ReasoningSelect({ value, disabled, onChange }: { value: ThinkingMode; disabled: boolean; onChange: (value: ThinkingMode) => void }): ReactNode { // Share one control between full and compact chat.
  const [open, setOpen] = useState(false); // Show the heading only while choosing a level.
  const [active, setActive] = useState(value); // Keyboard exploration does not commit a setting.
  const root = useRef<HTMLDivElement>(null); // Detect clicks outside this menu.
  const button = useRef<HTMLButtonElement>(null); // Retain focus on the combobox while choosing.
  const menuId: string = useId(); // Give each mounted surface its own accessible menu identifier.
  useEffect((): void => { if (disabled) setOpen(false); }, [disabled]); // Close when a run locks the setting.
  useEffect(() => { // Close when users click elsewhere without changing the selected mode.
    if (!open) return; // Listen only while the menu is visible.
    const outside = (event: PointerEvent): void => { if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false); }; // Preserve the clicked control's own behavior.
    document.addEventListener("pointerdown", outside); // Support mouse, pen, and touch.
    return (): void => document.removeEventListener("pointerdown", outside); // Release listeners on closing and unmounting.
  }, [open]); // Keep unsent drafts outside this presentation component.
  const choose = (mode: ThinkingMode): void => { onChange(mode); setOpen(false); button.current?.focus(); }; // Commit once and restore keyboard focus.
  const keyDown = (event: KeyboardEvent<HTMLButtonElement>): void => { // Follow the select-only combobox keyboard pattern.
    if (event.key === "Tab") { setOpen(false); return; } // Let normal tab navigation continue.
    if (event.key === "Escape" && open) { event.preventDefault(); event.stopPropagation(); setOpen(false); return; } // Close this menu before the surrounding compact panel.
    if (event.key === "Enter" || event.key === " ") { // Keep Enter from submitting the chat form.
      event.preventDefault(); // Handle opening and selection inside the control.
      if (open) choose(active); else { setActive(value); setOpen(true); } // Show the selected level on opening.
      return; // Avoid the browser's generated button click.
    } // Arrow navigation changes only the highlighted option until confirmed.
    if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) { // Support familiar keyboard navigation.
      event.preventDefault(); // Do not scroll the message history.
      const index: number = MODES.indexOf(open ? active : value); // Start from the actual selected mode.
      const next: number = event.key === "Home" ? 0 : event.key === "End" ? MODES.length - 1 : Math.max(0, Math.min(MODES.length - 1, index + (event.key === "ArrowDown" ? 1 : -1))); // Keep focus within the four choices.
      setActive(MODES[next]); setOpen(true); // Reveal the menu and its new active option.
    } // No setting is changed merely by opening the menu.
  }; // Pointer and keyboard selection share the same commit path.
  return ( // Render the popup in the DOM so every row has identical centering.
    <div className="ov-thinking-control" ref={root} onBlur={(event): void => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOpen(false); }}>
      <button ref={button} className="ov-reasoning-trigger" type="button" role="combobox" aria-label="Reasoning" aria-haspopup="listbox" aria-expanded={open} aria-controls={open ? menuId : undefined} aria-activedescendant={open ? `${menuId}-${active}` : undefined} title={`Current mode: ${label(value)}`} disabled={disabled} onKeyDown={keyDown} onClick={(): void => { setActive(value); setOpen(!open); }}>
        <span>{label(value)}</span><span className="ov-reasoning-chevron" aria-hidden="true">⌄</span>
      </button>
      {open && <div className="ov-reasoning-menu">
        <div className="ov-reasoning-heading" id={`${menuId}-heading`}>Reasoning</div>
        <div id={menuId} role="listbox" aria-labelledby={`${menuId}-heading`}>
          {MODES.map((mode: ThinkingMode): ReactNode => <button type="button" role="option" id={`${menuId}-${mode}`} key={mode} tabIndex={-1} aria-selected={mode === value} className={`ov-reasoning-option${mode === active ? " ov-reasoning-active" : ""}`} onPointerMove={(): void => setActive(mode)} onMouseDown={(event): void => event.preventDefault()} onClick={(): void => choose(mode)}>{label(mode)}</button>)}
        </div>
      </div>}
    </div>
  ); // Keep the selected level visible while the menu is closed.
} // End the shared reasoning selector.
