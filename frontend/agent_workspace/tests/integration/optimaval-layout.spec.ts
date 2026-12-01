import { expect, test, type Page } from "@playwright/test"; // Exercise the real combined LangHost backend.

async function openSide(page: Page): Promise<void> {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click();
} // Open chat without navigating the storefront.
async function loginSide(page: Page): Promise<void> {
  // Authenticate through the actual shared account dialog.
  await openSide(page);
  await page.getByRole("button", { name: "Log in", exact: true }).click(); // Start login inside the side panel.
  const account = page.getByRole("dialog", { name: "Account", exact: true }); // Keep selectors scoped to the credential form.
  await account.locator('input[type="email"]').fill("customer@example.com");
  await account
    .getByPlaceholder("Enter your password")
    .fill("synthetic-test-password");
  await account.locator('button[type="submit"]').click(); // Use disposable fixture credentials only.
  await expect(account).toHaveCount(0);
  await expect(
    page.getByRole("textbox", { name: "Message Optimaval" }),
  ).toBeVisible(); // Require verified account restoration and the lazy controller.
} // End side-panel login.

test("launcher, two welcome actions, resizing, and six responsive guest screenshots", async ({
  page,
}): Promise<void> => {
  // Review the requested appearance in real Chromium.
  const errors: string[] = [];
  page.on("pageerror", (error): void => {
    errors.push(error.message);
  }); // Detect application runtime failures without recording credentials.
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/"); // Start at the original storefront.
  await expect(
    page
      .getByRole("navigation")
      .first()
      .getByRole("link", { name: "Optimaval", exact: true }),
  ).toHaveCount(0); // Remove the old navbar entry.
  const launcher = page.getByRole("button", {
    name: "Open Optimaval chat",
    exact: true,
  }); // Reuse the accessible floating control.
  const before = await launcher.boundingBox();
  expect(before).not.toBeNull(); // Locate the initial bottom-right position.
  await launcher.hover();
  const glow: string = await launcher.evaluate(
    (element): string => getComputedStyle(element).boxShadow,
  );
  expect(glow).not.toBe("none"); // Check the visible hover treatment.
  await page.mouse.move(before!.x + 28, before!.y + 28);
  await page.mouse.down();
  await page.mouse.move(before!.x - 150, before!.y - 100, { steps: 8 });
  await page.mouse.up(); // Move the launcher without activating it.
  await expect(page.locator(".ov-side-panel")).toHaveCount(0);
  const moved = await launcher.boundingBox();
  expect(moved!.x).toBeLessThan(before!.x - 100); // Distinguish a drag from a click.
  await page.reload();
  await expect(launcher).toBeVisible();
  expect((await launcher.boundingBox())!.x).toBeCloseTo(moved!.x, 0); // Restore the saved non-private layout preference.
  await launcher.click();
  await expect(page.getByText("STYLES WITH AI", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Customer services, styling and beyond that!", {
      exact: true,
    }),
  ).toBeVisible(); // Preserve exact requested copy.
  await page.getByRole("button", { name: "Sign up", exact: true }).click();
  await expect(page.getByPlaceholder("Nguyen Van A")).toBeVisible(); // Open registration directly.
  await page
    .getByRole("button", { name: "Close authentication modal" })
    .click();
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await expect(page.getByPlaceholder("Enter your password")).toBeVisible(); // Opening login must reset the modal entry tab.
  await page
    .getByRole("button", { name: "Close authentication modal" })
    .click();
  const divider = page.getByRole("separator", {
    name: "Resize storefront and chat",
  }); // Return to layout controls.
  await divider.focus();
  const initial: number = Number(await divider.getAttribute("aria-valuenow"));
  await page.keyboard.press("ArrowLeft");
  await expect(divider).toHaveAttribute("aria-valuenow", String(initial + 16)); // Resize by keyboard.
  const handle = await divider.boundingBox();
  await page.mouse.move(handle!.x + 4, 360);
  await page.mouse.down();
  await page.mouse.move(handle!.x - 44, 360, { steps: 6 });
  await page.mouse.up();
  expect(Number(await divider.getAttribute("aria-valuenow"))).toBeGreaterThan(
    initial + 30,
  ); // Resize the actual left and right columns by dragging.
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    // Inspect the approved desktop, narrow, and mobile sizes.
    await page.setViewportSize(viewport); // Re-clamp saved geometry to the available space.
    for (const theme of ["light", "dark"]) {
      // Check both existing themes.
      await page
        .getByRole("button", { name: "Close Optimaval chat", exact: true })
        .click(); // Expose the storefront appearance switch.
      if ((await page.locator("html").getAttribute("data-theme")) !== theme)
        await page
          .getByRole("button", { name: /^Switch to .* theme$/ })
          .click(); // Use the actual theme control.
      await launcher.click();
      await expect(
        page.getByRole("heading", { name: "Welcome to Optimaval" }),
      ).toBeVisible(); // Wait for the compact welcome surface.
      expect(
        await page.evaluate(
          (): boolean => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false); // Reject page-wide horizontal overflow.
      await page.screenshot({
        path: `agent_workspace/artifacts/optimaval-side-guest-${viewport.width}-${theme}.png`,
      }); // Keep visual evidence free of network traces.
    } // End theme review.
  } // End viewport review.
  await page.keyboard.press("Escape");
  await expect(page.locator(".ov-side-panel")).toHaveCount(0);
  expect(errors).toEqual([]); // Verify keyboard closing and clean application rendering.
}); // End guest and layout coverage.

test("Secure side chat transfers its draft and active run to the full page once", async ({
  page,
}): Promise<void> => {
  // Preserve the same controller during view changes.
  await loginSide(page);
  await expect(page).toHaveURL(/\/$/); // Login from chat must retain the storefront route.
  await expect(
    page.getByRole("combobox", { name: "Agent security mode" }),
  ).toHaveCount(0);
  await expect(page.getByText("Secure", { exact: true })).toBeVisible(); // Keep compact mode simple and fixed.
  let submitted: number = 0;
  page.on("request", (request): void => {
    if (
      request.method() === "POST" &&
      /\/threads\/[^/]+\/runs\/stream$/.test(new URL(request.url()).pathname)
    )
      submitted += 1;
  }); // Count accepted submissions without storing request data.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" });
  await composer.fill("Slow response");
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Start real native streaming through the deterministic provider fixture.
  await expect(
    page.getByRole("button", { name: "Stop current run" }),
  ).toBeVisible();
  await expect(page).toHaveURL(/\/$/); // A compact send must not redirect the storefront.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click();
  await expect(page).toHaveURL(/\/optimaval\/chat\/[a-f0-9-]+$/); // Transfer the exact accepted thread.
  await expect(
    page.getByText("Completed test response.", { exact: true }).last(),
  ).toBeVisible({ timeout: 30000 });
  await expect(composer).toHaveValue("", { timeout: 30000 });
  expect(submitted).toBe(1); // Require one run and a confirmed cleared submission.
  await composer.fill("A draft to keep between views");
  await page.getByRole("link", { name: "Common Days Logo" }).click();
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click();
  await expect(composer).toHaveValue("A draft to keep between views"); // Retain unsent text without saving it in browser storage.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click();
  await expect(composer).toHaveValue("A draft to keep between views"); // Transfer the draft back to full chat.
  const history = page.getByRole("separator", {
    name: "Resize conversation panel",
  });
  await history.focus();
  await page.keyboard.press("ArrowRight");
  await expect(history).toHaveAttribute("aria-valuenow", "274"); // Resize the full-page conversation panel.
  const selected = page.locator(".ov-thread-selected");
  await selected
    .getByRole("button", { name: "Rename conversation", exact: true })
    .click();
  const rename = page.getByRole("dialog", {
    name: "Rename conversation",
    exact: true,
  });
  await rename
    .getByRole("textbox", { name: "Conversation title" })
    .fill("One shared conversation");
  await rename.getByRole("button", { name: "Save title", exact: true }).click();
  await expect(selected).toContainText("One shared conversation"); // Rename from the left panel without a conversation toolbar.
  await expect(
    page.getByText("Your shopping assistant", { exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByText("Your private workspace", { exact: false }),
  ).toHaveCount(0);
  await expect(page.locator(".ov-chat-toolbar")).toHaveCount(0); // Verify the requested removals.
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    // Inspect authenticated chat at every approved size.
    await page.setViewportSize(viewport); // Exercise the existing full-page mobile history drawer.
    for (const theme of ["light", "dark"]) {
      if ((await page.locator("html").getAttribute("data-theme")) !== theme)
        await page
          .getByRole("button", { name: /^Switch to .* theme$/ })
          .click();
      await expect(composer).toBeVisible();
      expect(
        await page.evaluate(
          (): boolean => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false);
      await page.screenshot({
        path: `agent_workspace/artifacts/optimaval-full-${viewport.width}-${theme}.png`,
      });
    } // Save both themes for visual inspection.
  } // End authenticated viewport review.
}); // End shared conversation coverage.

test("chat omits location controls and the refund review notice", async ({ page }): Promise<void> => {
  await loginSide(page); // Open authenticated compact chat.
  await expect(page.getByRole("button", { name: "Share location", exact: true })).toHaveCount(0); // Keep sharing absent.
  await expect(page.getByRole("button", { name: "Enter location", exact: true })).toHaveCount(0); // Keep manual entry absent.
  await expect(page.getByText("Refund review always on", { exact: false })).toHaveCount(0); // Hide the redundant notice.
}); // Keep review enforcement in the backend.

test("Secure selection, pending review, and long messages survive compact and full view changes", async ({
  page,
}): Promise<void> => {
  // Cover continuity beyond a completed ordinary answer.
  await loginSide(page); // Start on the storefront with a verified customer.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Use the same accessible composer in either view.
  await composer.fill("Hello from Secure"); // Establish the previous Secure conversation.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Accept one native run.
  await expect(composer).toHaveValue("", { timeout: 30000 }); // Wait for its confirmed completion.
  const picker = page.getByRole("combobox", { name: "Secure conversations" }); // Read the selected durable thread.
  const secure: string = await picker.inputValue(); // Keep this identifier in memory only.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click(); // Visit Comparison through the full workspace.
  await page.getByRole("button", { name: /New conversation/ }).click(); // Create a separate fixed-mode conversation.
  await page
    .getByRole("combobox", { name: "Agent security mode" })
    .selectOption("comparison"); // Keep Comparison outside compact chat.
  await composer.fill("Hello from Comparison"); // Use an ordinary deterministic response.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Start its own native run.
  await expect(composer).toHaveValue("", { timeout: 30000 }); // Wait for the saved graph metadata.
  const comparison: string = page.url(); // Preserve its original identity and mode.
  await page.getByRole("link", { name: "Common Days Logo" }).click(); // Return through client-side navigation.
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click(); // Reopen only the Secure surface.
  await expect(picker).toHaveValue(secure); // Reuse the previous Secure conversation instead of changing Comparison mode.
  await page
    .getByRole("button", { name: "New conversation", exact: true })
    .click(); // Create a new Secure draft without navigation.
  await expect(page).toHaveURL(/\/$/); // Leave the storefront usable.
  await composer.fill("refund 99999"); // Reach the mandatory refund review boundary.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Submit once and wait for the saved interrupt.
  const review = page.getByRole("region", { name: "Refund action review" }); // Observe the same persisted action on both surfaces.
  await expect(review).toBeVisible({ timeout: 30000 }); // Require actual graph execution.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click(); // Transfer the pending review.
  await expect(review).toBeVisible(); // Do not resume or submit another run during navigation.
  await expect(
    page
      .locator(".ov-thread-selected")
      .getByRole("button", { name: "Delete conversation", exact: true }),
  ).toBeDisabled(); // Preserve unfinished-work restrictions in the left panel.
  await page.getByRole("link", { name: "Common Days Logo" }).click(); // Return while the decision remains pending.
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click(); // Restore the same selected Secure review.
  await expect(review).toBeVisible(); // Keep the pending decision intact.
  await review.getByRole("button", { name: "Reject", exact: true }).click(); // Finish without a business write.
  await expect(review).toHaveCount(0); // Require the saved review to be resolved.
  await expect(composer).toBeEnabled(); // Wait for the accepted resume to complete.
  await composer.fill("Long response"); // Exercise prose, an unbroken reference, and wide code.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Use the actual native stream and deterministic provider.
  await expect(composer).toHaveValue("", { timeout: 30000 }); // Wait for complete long-message rendering.
  await expect(page.locator(".ov-message-assistant").last()).toContainText(
    "LongReference",
  ); // Require the long response to be visible in the transcript.
  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 390, height: 844 },
  ]) {
    // Review all requested compact layouts.
    await page.setViewportSize(viewport); // Clamp the resizable column and activate the mobile overlay.
    for (const theme of ["light", "dark"]) {
      // Inspect the actual shared appearance variables.
      await page
        .getByRole("button", { name: "Close Optimaval chat", exact: true })
        .click(); // Expose the storefront theme control.
      if ((await page.locator("html").getAttribute("data-theme")) !== theme)
        await page
          .getByRole("button", { name: /^Switch to .* theme$/ })
          .click(); // Change appearance through the UI.
      await page
        .getByRole("button", { name: "Open Optimaval chat", exact: true })
        .click(); // Preserve the selected conversation and transcript.
      const bounds = await composer.boundingBox(); // Check the visible composer instead of relying only on DOM presence.
      expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(viewport.height); // Keep composing available below a long message.
      expect(
        await page.evaluate(
          (): boolean => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false); // Reject horizontal page overflow.
      await page.screenshot({
        path: `agent_workspace/artifacts/optimaval-side-chat-${viewport.width}-${theme}.png`,
      }); // Save ignored visual evidence for human inspection.
    } // End theme review.
  } // End viewport review.
  await page
    .getByRole("link", { name: "Open full Optimaval", exact: true })
    .click(); // Reopen the current Secure conversation without resetting the shared controller.
  await composer.fill("Discard this draft with its conversation"); // Cover deletion while unsent text is present.
  await page
    .getByRole("button", { name: "Open conversation history", exact: true })
    .click(); // Expose row actions through the mobile history drawer.
  await page
    .locator(".ov-thread-selected")
    .getByRole("button", { name: "Delete conversation", exact: true })
    .click(); // Delete the completed Secure selection.
  await page
    .getByRole("dialog", { name: "Delete this conversation?", exact: true })
    .getByRole("button", { name: "Delete conversation", exact: true })
    .click(); // Confirm its removal.
  await expect(composer).toHaveValue("", { timeout: 30000 }); // Clear the deleted conversation's private draft.
  await page
    .getByRole("button", { name: "Open conversation history", exact: true })
    .click(); // Reopen the drawer after deletion closes the selected history view.
  await page
    .locator(".ov-thread-row")
    .filter({ hasText: "Hello from Comparison" })
    .locator("button")
    .first()
    .click(); // Select the existing Comparison conversation through client-side navigation.
  await expect(page).toHaveURL(comparison); // Preserve its original saved identity.
  await expect(
    page.getByRole("combobox", { name: "Agent security mode" }),
  ).toHaveValue("comparison"); // Compact selection must never rewrite a saved graph mode.
  await page.getByRole("link", { name: "Common Days Logo" }).click(); // Keep the same account-scoped controller mounted.
  await page
    .getByRole("button", { name: "Open Optimaval chat", exact: true })
    .click(); // Reopen compact chat after the previous Secure thread was deleted.
  await expect(picker).toHaveValue(""); // Start a new Secure draft instead of selecting the deleted identifier.
}); // End mode, review, and long-message continuity coverage.
