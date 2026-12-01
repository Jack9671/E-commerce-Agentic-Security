import { expect, test, type Page } from "@playwright/test"; // Exercise actual native runs against the guarded backend.
import { readFileSync } from "node:fs"; // Read synthetic pixels only.
import { fileURLToPath } from "node:url"; // Resolve fixture paths on Windows.

const image: string = fileURLToPath(
  new URL("../../fixtures/red-square.png", import.meta.url),
); // Reuse one public red square.
const bytes: Buffer = readFileSync(image); // Keep private images out of tests.

async function dropImage(page: Page, name: string = "red-square.png", type: string = "image/png"): Promise<void> { // Exercise the retained attachment path.
  await page.locator(".ov-composer").evaluate((element, file): void => { // Dispatch a browser file drop.
    const transfer: DataTransfer = new DataTransfer(); // Carry synthetic fixture bytes.
    transfer.items.add(new File([Uint8Array.from(atob(file.base64), (character): number => character.charCodeAt(0))], file.name, { type: file.type })); // Preserve the requested media type.
    element.dispatchEvent(new DragEvent("drop", { dataTransfer: transfer, bubbles: true, cancelable: true })); // Use the application's actual handler.
  }, { base64: bytes.toString("base64"), name, type }); // Never upload private image data.
} // End synthetic drop helper.

async function login(page: Page): Promise<void> {
  // Use the real account dialog.
  await page.goto("/"); // Preserve the storefront during compact chat.
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click(); // Open the shared session.
  await page.getByRole("button", { name: "Log in", exact: true }).click(); // Use existing authentication.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Scope credential selectors.
  await dialog.locator('input[type="email"]').fill("customer@example.com"); // Use disposable fixture identity.
  await dialog
    .getByPlaceholder("Enter your password")
    .fill("synthetic-test-password"); // Never use real customer credentials.
  await dialog.locator('button[type="submit"]').click(); // Obtain a real backend token.
  await expect(dialog).toHaveCount(0, {timeout:30000}); // Wait for authentication.
  await expect(
    page.getByRole("textbox", { name: "Message Optimaval" }),
  ).toBeVisible(); // Wait for the shared composer.
} // End side login.

test("image prompts preserve drafts, saved images, and responsive full/compact views", async ({
  page,
}): Promise<void> => {
  // Cover native transport plus appearance.
  await login(page); // Keep all backend writes disposable.
  await expect(page.getByRole("combobox", {name:"Agent security mode"})).toHaveCount(0); // Expose one agent only.
  await expect(page.locator("body")).not.toContainText(/Non Secure|Secure agent|security mode/i); // Keep internal policy names outside the product UI.
  let submissions: number = 0; // Count actual runs without storing their payloads.
  page.on("request", (request): void => {
    if (
      request.method() === "POST" &&
      /\/threads\/[^/]+\/runs\/stream$/.test(new URL(request.url()).pathname)
    )
      submissions += 1;
  }); // Never retry uncertain writes.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Reuse one shared text draft.
  await dropImage(page); // Attach through the retained drop interaction.
  await expect(page.getByRole("button", { name: "Attach Images", exact: true })).toHaveCount(0); // Keep the removed button absent.
  await expect(page.locator(".ov-composer")).not.toContainText(/4 images max|Images are saved|Shift\+Enter/); // Keep helper text out of the composer.
  await expect(page.locator(".ov-composer-bottom .ov-small")).toHaveCount(0); // Remove the old Optimaval footer while retaining accessible field labels.
  await expect(
    page.getByRole("button", { name: "Remove red-square.png" }),
  ).toBeVisible(); // Show a removable preview.
  await composer.fill("Which shoes match this outfit?"); // Keep text with the attachment.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click(); // Move to full chat without sending.
  await expect(composer).toHaveValue("Which shoes match this outfit?"); // Retain text.
  await expect(
    page.getByRole("button", { name: "Remove red-square.png" }),
  ).toBeVisible(); // Retain image bytes.
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    // Inspect the requested sizes.
    await page.setViewportSize(viewport); // Use real responsive layout.
    for (const theme of ["light", "dark"]) {
      // Inspect both existing themes.
      if ((await page.locator("html").getAttribute("data-theme")) !== theme)
        await page
          .getByRole("button", { name: /^Switch to .* theme$/ })
          .click(); // Use the application theme control.
      await expect(
        page.getByRole("button", { name: "Send message", exact: true }),
      ).toBeInViewport(); // Keep the composer reachable.
      expect(
        await page.evaluate(
          (): boolean => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false); // Reject horizontal overflow.
      await page.screenshot({
        path: `agent_workspace/artifacts/images-full-${viewport.width}-${theme}.png`,
      }); // Save synthetic evidence only.
    } // End full themes.
  } // End full sizes.
  await composer.fill(""); // Verify image-only submission.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Send once through native streaming.
  await expect(
    page
      .getByText("Received 1 verified image attachments.", { exact: true })
      .last(),
  ).toBeVisible({ timeout: 45000 }); // The fixture validates bytes at the model boundary.
  await expect(page.locator(".ov-image-drafts img")).toHaveCount(0, {timeout:30000}); // Clear accepted attachments.
  expect(submissions).toBe(1); // Require exactly one run.
  await page.reload(); // Reopen the saved conversation.
  await page.getByRole("button", { name: "View attached image 1" }).click(); // Open the saved image accessibly.
  await expect(
    page.getByRole("dialog", { name: "Attached Image" }),
  ).toBeVisible(); // Verify larger-image view.
  await page.keyboard.press("Escape"); // Restore focus without navigating away.
  await expect(
    page.getByRole("dialog", { name: "Attached Image" }),
  ).toHaveCount(0); // Close accessibly.
  await page.getByRole("link", { name: "Common Days Logo" }).click(); // Return to the storefront.
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click(); // Reuse the saved Secure conversation.
  await expect(
    page.getByRole("button", { name: "View attached image 1" }),
  ).toBeVisible(); // Show saved images in compact chat too.
  await dropImage(page, "bad.gif", "image/gif"); // Reject unsupported format locally.
  await expect(
    page.getByRole("alert").filter({ hasText: "JPEG, PNG, or WebP" }),
  ).toBeVisible(); // Preserve the conversation.
  await composer.evaluate((element, base64): void => {
    const transfer = new DataTransfer();
    transfer.items.add(
      new File(
        [Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))],
        "pasted.png",
        { type: "image/png" },
      ),
    );
    element.dispatchEvent(
      new ClipboardEvent("paste", {
        clipboardData: transfer,
        bubbles: true,
        cancelable: true,
      }),
    );
  }, bytes.toString("base64")); // Exercise clipboard image paste.
  await expect(
    page.getByRole("button", { name: "Remove pasted.png" }),
  ).toBeVisible(); // Show pasted preview.
  await page.getByRole("button", { name: "Remove pasted.png" }).click(); // Remove without submitting.
  await page.locator(".ov-composer").evaluate((element, base64): void => {
    const transfer = new DataTransfer();
    transfer.items.add(
      new File(
        [Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))],
        "dropped.png",
        { type: "image/png" },
      ),
    );
    element.dispatchEvent(
      new DragEvent("drop", {
        dataTransfer: transfer,
        bubbles: true,
        cancelable: true,
      }),
    );
  }, bytes.toString("base64")); // Exercise file drop.
  await expect(
    page.getByRole("button", { name: "Remove dropped.png" }),
  ).toBeVisible(); // Show dropped preview.
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    // Capture compact appearance too.
    await page.setViewportSize(viewport); // Preserve the same unsent image.
    for (const theme of ["light", "dark"]) {
      // Inspect existing themes.
      if ((await page.locator("html").getAttribute("data-theme")) !== theme) {
        await page
          .getByRole("button", { name: "Close Optimaval chat", exact: true })
          .click();
        await page
          .getByRole("button", { name: /^Switch to .* theme$/ })
          .click();
        await page
          .getByRole("button", { name: "Open Optimaval chat", exact: true })
          .click();
      } // Use the real theme control.
      await expect(
        page.getByRole("textbox", { name: "Message Optimaval" }),
      ).toBeInViewport(); // Keep attachments reachable.
      await page.screenshot({
        path: `agent_workspace/artifacts/images-compact-${viewport.width}-${theme}.png`,
      }); // Save bounded synthetic screenshots.
    } // End compact themes.
  } // End compact sizes.
  await composer.fill("Keep this draft after a failed send"); // Preserve text while an image submission is rejected.
  await page.route("**/threads/*/runs/stream", async (route): Promise<void> => { await route.fulfill({status:400,contentType:"application/json",body:JSON.stringify({detail:"Synthetic rejected image submission"})}); }); // Do not send the rejected test write to the backend.
  await page.getByRole("button", {name:"Send message",exact:true}).click(); // Exercise the actual failure path once.
  await expect(page.locator(".ov-chat-error")).toBeVisible(); // Report the failed or uncertain submission.
  await expect(composer).toHaveValue("Keep this draft after a failed send"); // Retain user text.
  await expect(page.getByRole("button", {name:"Remove dropped.png"})).toBeVisible(); // Retain attachments for deliberate recovery.
  expect(submissions).toBe(2); // Include one successful native run and one rejected attempt, without retries.
}); // End image browser coverage.
