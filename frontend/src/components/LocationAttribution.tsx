import type { ReactNode } from "react"; // Keep attribution lightweight.
import { useOptimaval } from "../context/OptimavalContext"; // Read the same session-owned resolved location.

export function LocationAttribution(): ReactNode { // Credit providers wherever the active location is used.
  const { location } = useOptimaval(); // Never trigger a lookup from presentation.
  if (!location.enabled || !location.location?.address || !location.value) return null; // Hide obsolete or revoked results.
  return <p className="location-attribution"><span>Powered by <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a></span><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a></p>; // Wrap whole credits on narrow screens so the launcher cannot obscure the final words.
} // End location attribution.
