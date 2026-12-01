import { useCallback, useEffect, useRef, useState } from "react"; // Keep consent in account-scoped memory.

import { ApiError } from "../lib/api"; // Display only safe server-authored lookup failures.
import { reverseLocation, type ResolvedLocation } from "../lib/location"; // Keep the provider key on the agent backend.

type SharedLocation = { text: string; capturedAt: number; source: "browser" | "manual"; address?: string }; // Keep actual precision.
const MAX_AGE: number = 15 * 60 * 1000; // Refresh only before intentional submissions.

export function useAgentLocation(accountId: number | undefined) { // Own the session preference.
  const [location, setLocation] = useState<SharedLocation | null>(null); // Never persist coordinates.
  const [enabled, setEnabled] = useState<boolean>(false); // Default to off.
  const [sharing, setSharing] = useState<boolean>(false); // Display pending device access.
  const [error, setError] = useState<string>(""); // Explain distinct browser failures.
  const [resolving, setResolving] = useState<boolean>(false); // Distinguish provider lookup from device permission.
  const [lookupError, setLookupError] = useState<string>(""); // Keep usable coordinates after provider failure.
  const lookup = useRef<AbortController | null>(null); // Cancel in-flight address requests on revocation.
  const [now, setNow] = useState<number>(Date.now); // Update expiry feedback for existing internal consumers.
  const fix = useRef<SharedLocation | null>(null); // Read the latest fix synchronously.
  const consent = useRef<boolean>(false); // Revoke sharing before the next render.
  const generation = useRef<number>(0); // Invalidate old callbacks.
  const owner = useRef<number | undefined>(accountId); // Bind requests to verified identity.
  const pending = useRef<Promise<string | null> | null>(null); // Share one pending request.
  const cancel = useRef<(() => void) | null>(null); // Release awaiting submissions on cancellation.
  const clear = useCallback((): void => { // Disable and discard current sharing.
    generation.current += 1; // Ignore already-issued callbacks.
    lookup.current?.abort(); lookup.current = null; // Stop pending address work before clearing consent.
    consent.current = false; // Apply revocation immediately.
    fix.current = null; // Remove the current coordinates.
    cancel.current?.(); // Resolve pending preparation without location.
    cancel.current = null; // Release the resolver.
    pending.current = null; // Allow a later explicit opt-in.
    setLocation(null); // Clear rendered location.
    setEnabled(false); // Reset the switch.
    setSharing(false); // Stop pending feedback.
    setError(""); // Clear obsolete errors.
    setResolving(false); setLookupError(""); // Clear obsolete address state.
  }, []); // Keep cancellation stable.
  if (owner.current !== accountId) { // Invalidate old-account access synchronously.
    owner.current = accountId; // Record the new identity.
    generation.current += 1; // Ignore old-account callbacks.
    lookup.current?.abort(); // Cancel the previous account's provider request synchronously.
    consent.current = false; // Do not inherit consent.
    fix.current = null; // Do not expose old coordinates.
  } // Effects also reset rendered state.
  useEffect((): void => { clear(); }, [accountId, clear]); // Reset on login, logout, and switching.
  useEffect(() => { if (!location) return; const timer: number = window.setInterval((): void => setNow(Date.now()), 60000); return (): void => window.clearInterval(timer); }, [location]); // Expiry never triggers device access.
  useEffect(() => (): void => { generation.current += 1; lookup.current?.abort(); cancel.current?.(); }, []); // Cancel on unmount.
  useEffect(() => { // Observe revocation without requesting location.
    let active: boolean = true; // Ignore a late permission query.
    let permission: PermissionStatus | null = null; // Clean up our listener.
    const changed = (): void => { // Revoke app sharing and explain a denied active request.
      if (permission?.state !== "denied" || (!consent.current && !pending.current)) return; // Ignore unrelated permission changes.
      clear(); // Cancel requests and discard current coordinates.
      setError("Location permission was denied. Allow location in your browser's site settings, then try again."); // Keep denial actionable even when its event precedes the device callback.
    }; // Observe denial during both acquisition and enabled sharing.
    if (navigator.permissions) void navigator.permissions.query({ name: "geolocation" }).then((result: PermissionStatus): void => { // Querying does not prompt.
      if (!active) return; // Ignore obsolete results.
      permission = result; // Retain the permission object.
      result.addEventListener("change", changed); // Watch pending and successful requests.
    }).catch((): void => undefined); // Older browsers can still request a position.
    return (): void => { active = false; permission?.removeEventListener("change", changed); }; // Release listeners.
  }, [clear]); // Keep one observer per session.
  const share = useCallback((): Promise<string | null> => { // Request only after explicit opt-in or opted-in submission.
    if (pending.current) return pending.current; // Avoid duplicate device requests.
    if (owner.current === undefined) return Promise.resolve(null); // Guests cannot enable account settings.
    const unavailable: string = !window.isSecureContext ? "Location requires a secure HTTPS page or localhost." : !navigator.geolocation ? "This browser does not support location sharing." : ""; // Distinguish support failures.
    if (unavailable) { setError(unavailable); return Promise.resolve(null); } // Explain the actual cause.
    const version: number = ++generation.current; // Bind this request to current consent.
    setSharing(true); // Display Requesting Location.
    setError(""); // Clear previous errors on retry.
    setLookupError(""); // Clear the previous provider error on a new device reading.
    let resolveRequest!: (value: string | null) => void; // Initialize before synchronous test callbacks.
    const request: Promise<string | null> = new Promise((resolve): void => { resolveRequest = resolve; }); // Await one result.
    pending.current = request; // Reuse it for concurrent callers.
    cancel.current = (): void => resolveRequest(null); // Disabling does not wait for a device timeout.
    const finish = (value: string | null): void => { pending.current = null; cancel.current = null; lookup.current = null; setSharing(false); setResolving(false); resolveRequest(value); }; // Complete one request.
    navigator.geolocation.getCurrentPosition((position: GeolocationPosition): void => { // Acquire one position.
      if (generation.current !== version) return; // Ignore cleared or previous-account requests.
      const capturedAt: number = position.timestamp; // Preserve the actual capture time.
      const coordinates: string = `Browser-shared coordinates: latitude ${position.coords.latitude.toFixed(6)}, longitude ${position.coords.longitude.toFixed(6)}; reported accuracy ${Math.ceil(position.coords.accuracy)} metres; captured at ${new Date(capturedAt).toISOString()}.`; // Describe device precision honestly.
      const text: string = `${coordinates} Place name unavailable; no street address has been verified.`; // Preserve coordinates if lookup fails.
      fix.current = { text, capturedAt, source: "browser" }; // Store only in memory.
      consent.current = true; // Enable only after success.
      setLocation(fix.current); // Publish the successful fix.
      setNow(Date.now()); // Refresh expiry feedback.
      setEnabled(true); // Show the switch on.
      setSharing(false); setResolving(true); // Device permission succeeded; address lookup is separate.
      const controller: AbortController = new AbortController(); // Bind cancellation to this exact reading.
      lookup.current = controller; // Let clear, logout, and account changes abort it.
      void reverseLocation(position.coords.latitude, position.coords.longitude, controller.signal).then((resolved: ResolvedLocation): void => { // Resolve only explicitly shared coordinates.
        if (generation.current !== version) return; // Reject results after cancellation or account changes.
        const detail: string = `Approximate reverse-geocoded place from Geoapify: ${resolved.address}; mapped result type ${resolved.result_type || "unspecified"}${resolved.distance_metres === null ? "" : `; mapped result distance ${Math.ceil(resolved.distance_metres)} metres`}. This is a nearby mapped result, not a verified exact device address.`; // Keep mapped precision separate from device accuracy.
        fix.current = { text: `${coordinates} ${detail}`, capturedAt, source: "browser", address: resolved.address }; // Retain only normalized session data.
        setLocation(fix.current); // Show the human-readable place in Settings.
        finish(Date.now() - capturedAt < MAX_AGE ? fix.current.text : null); // Preserve the original device capture time.
      }).catch((failure: unknown): void => { // Keep chat usable on provider failure.
        if (generation.current !== version) return; // Cancellation cannot restore location or errors.
        setLookupError(failure instanceof ApiError ? failure.message : "Address lookup is unavailable. Device coordinates are still available."); // Never expose transport details.
        finish(Date.now() - capturedAt < MAX_AGE ? text : null); // Fall back to this fresh reading only.
      }); // Do not retry failed lookups for the same reading.
    }, (failure: GeolocationPositionError): void => { // Keep chat usable after failure.
      if (generation.current !== version) return; // Ignore cancelled requests.
      fix.current = null; // Do not reuse expired coordinates.
      setLocation(null); // Clear rendered coordinates.
      if (failure.code === 1) { consent.current = false; setEnabled(false); } // Denial revokes sharing.
      setError(failure.code === 1 ? "Location permission was denied. Allow location in your browser's site settings, then try again." : failure.code === 3 ? "The location request timed out. Try again, or tell Optimaval your city in chat." : "Your device could not determine its location. Try again, or tell Optimaval your city in chat."); // Distinguish failure causes.
      finish(null); // An awaiting message proceeds without location.
    }, { timeout: 10000, maximumAge: 60000, enableHighAccuracy: false }); // Keep bounded acquisition options.
    return request; // Wait without retrying a message.
  }, []); // Read current identity and consent through refs.
  const prepare = useCallback(async (): Promise<string | null> => { // Resolve context before a deliberate chat submission.
    if (!consent.current) return null; // Pending initial opt-in is not yet consent.
    if (pending.current) return pending.current; // Await the address for an acquired device reading exactly once.
    if (fix.current && Date.now() - fix.current.capturedAt < MAX_AGE) return fix.current.text; // Reuse fresh coordinates.
    return share(); // Refresh expired coordinates once.
  }, [share]); // Keep the lazy controller's callback stable.
  const read = useCallback((): string | null => consent.current && fix.current && Date.now() - fix.current.capturedAt < MAX_AGE ? fix.current.text : null, []); // Recheck consent immediately before the native write.
  const setManual = (text: string): void => { // Preserve the existing internal adapter.
    const value: string = text.trim().replace(/\s+/g, " ").slice(0, 300); // Bound manual text.
    if (!value) return; // Ignore empty values.
    clear(); // Cancel pending device requests.
    fix.current = { text: `User-entered current place: ${value}`, capturedAt: Date.now(), source: "manual" }; // Keep compatibility without a UI form.
    consent.current = true; setEnabled(true); setLocation(fix.current); // Publish the explicit source.
  }; // Settings exposes browser sharing only.
  const refresh = (): void => { // Preserve explicit internal refresh.
    if (fix.current?.source === "manual") { fix.current = { ...fix.current, capturedAt: Date.now() }; setLocation(fix.current); } else void share(); // Confirm manual text or request a new fix.
  }; // Chat uses asynchronous preparation instead.
  const expired: boolean = Boolean(location && now - location.capturedAt >= MAX_AGE); // Submission also checks time directly.
  return { location, enabled, error, sharing, resolving, lookupError, expired, share, prepare, read, setManual, refresh, clear, value: read() }; // Keep the nullable native context contract.
} // End session-owned location.
