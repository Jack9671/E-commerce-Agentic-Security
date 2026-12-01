import type { ReactNode } from "react"; // Type the page's rendered output.
import { useStore } from "../context/StoreContext"; // Require a verified customer or seller.
import { useOptimaval } from "../context/OptimavalContext"; // Share consent with both chat surfaces.
import { LocationAttribution } from "../components/LocationAttribution"; // Credit the active address providers.
import "./settings.css"; // Use the site's semantic theme colors.

export function SettingsPage(): ReactNode { // Keep location preferences out of the chat toolbar.
  const { account, openAuthModal } = useStore(); // Reuse account authentication.
  const { location } = useOptimaval(); // Read one account-scoped location controller.
  if (!account) return ( // Protect direct links without losing the Settings destination.
    <main className="settings-page">
      <h1>Settings</h1>
      <p>Log in to manage your settings.</p>
      <button className="settings-login" onClick={(): void => openAuthModal({ tab: "login" })}>Log In</button>
    </main>
  ); // Authentication keeps this route open.
  return ( // Expose only the current session's preference.
    <main className="settings-page">
      <p className="settings-eyebrow">YOUR PREFERENCES</p>
      <h1>Settings</h1>
      <section className="settings-card" aria-labelledby="location-heading">
        <h2 id="location-heading">Location</h2>
        <div className="settings-location-row">
          <div>
            <h3 id="location-label">Share Location With Optimaval</h3>
            <p id="location-description">Share your device location with Optimaval for relevant styling and local assistance. Coordinates are sent through our backend to Geoapify to find an approximate address. Enabled for this session only.</p>
          </div>
          <button type="button" role="switch" aria-checked={location.enabled} aria-labelledby="location-label" aria-describedby="location-description" aria-busy={location.sharing} className="settings-switch" onClick={(): void => { if (location.enabled || location.sharing) location.clear(); else void location.share(); }}>
            <span className="settings-switch-knob" />
          </button>
        </div>
        <p className="settings-status" role="status">{location.sharing ? "Requesting Location…" : location.enabled ? "On · Location sharing is enabled for this session." : "Off · Your device location is not shared."}</p>
        {location.sharing && <p className="settings-note">Choose whether to allow location in your browser. Select the switch again to cancel.</p>}
        {location.error && <p className="settings-error" role="alert">{location.error}</p>}
        {location.resolving && <p className="settings-note" role="status">Finding Approximate Address…</p>}
        {location.enabled && location.location?.address && <p className="settings-address">Approximate Location: <strong>{location.location.address}</strong></p>}
        {location.lookupError && <p className="settings-error" role="alert">{location.lookupError}</p>}
        <LocationAttribution />
        <div className="settings-details">
          <p>Optimaval receives device coordinates, their reported accuracy, and an approximate address when available. A nearby mapped address does not confirm your exact building or improve device accuracy. Location is refreshed when needed before you send a chat message.</p>
          <p>Turning sharing off clears the current location from this session. It cannot remove location already sent in earlier conversations or change your browser’s site permission.</p>
          <p>You can also tell Optimaval your city directly in chat.</p>
        </div>
      </section>
    </main>
  ); // Leave browser permission requests behind the explicit switch action.
} // End Settings.
