import { memo, useEffect } from "react"; // Avoid rerendering the transport when presentation state changes.
import { useAgentChat } from "../hooks/useAgentChat"; // Load the official native client on demand.
import type { OptimavalControllerProps } from "../context/OptimavalContext"; // Keep the bridge contract independent of route components.

function OptimavalController({
  threadId,
  location,
  prepareLocation,
  readLocation,
  onSelect,
  onChange,
}: OptimavalControllerProps): null {
  // Own exactly one selected conversation transport.
  const chat = useAgentChat(threadId, onSelect, location, prepareLocation, readLocation); // Refresh inside the single-submission guard.
  useEffect((): void => {
    onChange(chat);
  }, [chat, onChange]); // Publish only actual transport renders.
  return null; // Presentation belongs to the full page or compact panel.
} // End the lazy transport bridge.

export default memo(OptimavalController); // Keep parent publication updates from creating a render loop.
