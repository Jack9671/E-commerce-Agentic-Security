import { useState, type ReactNode } from "react"; // Show an accessible enlarged attachment.
import { ConfirmDialog } from "./OptimavalShared"; // Reuse modal focus management and Escape handling.

export function ChatImageHistory({
  images,
}: {
  images?: { url: string }[];
}): ReactNode {
  // Render owned persisted attachments.
  const [selected, setSelected] = useState<string | null>(null); // Keep the image viewer local to this message.
  const safe: { url: string }[] = (images || []).filter((image): boolean =>
    /^data:image\/(jpeg|png|webp);base64,/.test(image.url),
  ); // Never render remote or executable URLs.
  return (
    <>
      {safe.length > 0 && (
        <div className="ov-image-grid">
          {safe.map(
            (image, index): ReactNode => (
              <button
                type="button"
                key={index}
                onClick={(): void => setSelected(image.url)}
                aria-label={`View attached image ${index + 1}`}
              >
                <img
                  src={image.url}
                  alt={`Attached image ${index + 1}`}
                  loading="lazy"
                />
              </button>
            ),
          )}
        </div>
      )}
      {selected && (
        <ConfirmDialog
          title="Attached Image"
          confirmLabel="Close"
          onConfirm={(): void => setSelected(null)}
          onClose={(): void => setSelected(null)}
        >
          <img
            className="ov-image-expanded"
            src={selected}
            alt="Enlarged attachment"
          />
        </ConfirmDialog>
      )}
    </>
  ); // Keep both chat surfaces identical.
} // End saved image rendering.
