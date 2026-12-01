export type ChatImage = { id: string; name: string; url: string }; // Keep draft images in account-scoped memory.
export const MAX_IMAGES: number = 4; // Match agent validation.
export const MAX_IMAGE_BYTES: number = 5 * 1024 * 1024; // Bound raw image bytes.

export async function readChatImage(file: File): Promise<ChatImage> {
  // Validate local selection, paste, and drop equally.
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type))
    throw new Error("Attach JPEG, PNG, or WebP images only."); // Exclude documents and GIFs.
  if (!file.size || file.size > MAX_IMAGE_BYTES)
    throw new Error("Each image must be at most 5 MiB."); // Bound memory before reading.
  const url: string = await new Promise<string>((resolve, reject): void => {
    // Retain bytes without creating temporary object URLs.
    const reader: FileReader = new FileReader(); // Read the bounded local file.
    reader.onload = (): void => resolve(String(reader.result)); // Use the native data URL format.
    reader.onerror = (): void =>
      reject(new Error("The image could not be read.")); // Preserve the remaining draft.
    reader.readAsDataURL(file); // Do not upload until deliberate submission.
  }); // Complete the asynchronous read.
  await new Promise<void>((resolve, reject): void => {
    // Verify browser decoding and dimensions.
    const image: HTMLImageElement = new Image(); // Keep previews independent of the DOM.
    image.onload = (): void => {
      // Match backend dimensional limits.
      if (
        Math.max(image.naturalWidth, image.naturalHeight) > 8192 ||
        image.naturalWidth * image.naturalHeight > 20_000_000
      )
        reject(
          new Error(
            "Use an image up to 8192 pixels per side and 20 megapixels.",
          ),
        ); // Explain oversized pixel dimensions.
      else resolve(); // The backend also checks actual format, animation, and integrity.
    }; // Finish decoding checks.
    image.onerror = (): void =>
      reject(new Error("The image is unreadable or its format is invalid.")); // Reject corrupt files.
    image.src = url; // Decode only the selected local bytes.
  }); // Release the temporary image when this promise ends.
  return { id: crypto.randomUUID(), name: file.name || "Pasted image", url }; // Preserve ordering and stable removal identity.
} // End shared attachment preparation.

export function imageContent(
  text: string,
  images: ChatImage[],
): string | Array<Record<string, unknown>> {
  // Build the existing native message content.
  if (!images.length) return text.trim(); // Preserve text-only wire compatibility.
  return [
    ...(text.trim() ? [{ type: "text", text: text.trim() }] : []),
    ...images.map(
      (image): Record<string, unknown> => ({
        type: "image_url",
        image_url: { url: image.url },
      }),
    ),
  ]; // Use DeepSeek's supported inline format.
} // End native content conversion.
