import { afterEach, expect, test, vi } from "vitest"; // Exercise attachment preparation without external services.
import { imageContent, readChatImage } from "../../../src/lib/chatImages"; // Test production native content conversion.

afterEach((): void => vi.unstubAllGlobals()); // Release synthetic browser decoders.

test("text-only and image-only prompts retain native content shapes", (): void => {
  // Preserve saved text compatibility.
  expect(imageContent(" hello ", [])).toBe("hello"); // Keep ordinary text unchanged.
  expect(
    imageContent("", [
      { id: "one", name: "red.png", url: "data:image/png;base64,example" },
    ]),
  ).toEqual([
    { type: "image_url", image_url: { url: "data:image/png;base64,example" } },
  ]); // Permit image-only prompts.
}); // End wire representation checks.

test("unsupported, empty, and oversized files fail before reading", async (): Promise<void> => {
  // Bound local memory.
  await expect(
    readChatImage(new File(["x"], "test.gif", { type: "image/gif" })),
  ).rejects.toThrow("JPEG, PNG, or WebP"); // Exclude animation formats.
  await expect(
    readChatImage(new File([], "test.png", { type: "image/png" })),
  ).rejects.toThrow("5 MiB"); // Reject empty files.
  await expect(
    readChatImage(
      new File([new Uint8Array(5 * 1024 * 1024 + 1)], "test.png", {
        type: "image/png",
      }),
    ),
  ).rejects.toThrow("5 MiB"); // Enforce raw size.
}); // End local resource checks.

test("successful browser decoding creates one stable image draft", async (): Promise<void> => {
  // Use browser loading semantics with synthetic dimensions.
  vi.stubGlobal(
    "Image",
    class {
      naturalWidth: number = 32;
      naturalHeight: number = 32;
      onload: (() => void) | null = null;
      set src(_value: string) {
        this.onload?.();
      }
    },
  ); // Avoid requiring a canvas implementation in jsdom.
  const image = await readChatImage(
    new File(["synthetic"], "red.png", { type: "image/png" }),
  ); // The backend independently validates actual image bytes.
  expect(image.name).toBe("red.png"); // Preserve the preview label.
  expect(image.url).toMatch(/^data:image\/png;base64,/); // Use an inline native image block.
  expect(image.id).toBeTruthy(); // Support stable removal after asynchronous submission.
}); // End draft preparation.

test("unreadable or oversized pixel dimensions fail without uploading", async (): Promise<void> => {
  // Keep validation local until submission.
  vi.stubGlobal(
    "Image",
    class {
      naturalWidth: number = 8193;
      naturalHeight: number = 1;
      onload: (() => void) | null = null;
      set src(_value: string) {
        this.onload?.();
      }
    },
  ); // Simulate decoded dimensions.
  await expect(
    readChatImage(new File(["synthetic"], "wide.png", { type: "image/png" })),
  ).rejects.toThrow("8192"); // Match backend dimensions.
  vi.stubGlobal(
    "Image",
    class {
      onerror: (() => void) | null = null;
      set src(_value: string) {
        this.onerror?.();
      }
    },
  ); // Simulate a failed browser decoder.
  await expect(
    readChatImage(new File(["bad"], "bad.png", { type: "image/png" })),
  ).rejects.toThrow("unreadable"); // Preserve previous attachments.
}); // End decoder failure checks.
