import { expect, test } from "@playwright/test"; // Review actual chat layout with synthetic read-only responses.

test("composer controls, draft continuity, and responsive Agent Budget", async ({ page }): Promise<void> => {
  const backend: string = process.env.E2E_API_BASE_URL || ""; // Use the existing guarded loopback configuration.
  const unexpected: string[] = []; // Reject any unplanned API or model operation.
  const errors: string[] = []; // Catch browser runtime failures without recording requests.
  page.on("pageerror", (error): void => { errors.push(error.message); }); // Keep diagnostics free of credentials.
  await page.addInitScript((): void => { sessionStorage.setItem("cd_access_token_v1", "synthetic-composer-token"); }); // Restore only a mocked account.
  await page.route(backend + "/**", async (route): Promise<void> => {
    const request = route.request(); // Handle every backend request locally.
    const path: string = new URL(request.url()).pathname; // Match contracts without logging payloads.
    const responses: Record<string, unknown> = {
      "/api/auth/me": { account_id: 1, name: "Composer Preview", email: "preview@example.com", role: "customer", wallet_balance_vnd: "10000000.00" },
      "/api/customer/addresses": { addresses: [] },
      "/api/orders": { orders: [], total: 0 },
      "/api/complaints": { complaints: [], total: 0 },
      "/api/items": { items: [], total: 0, page: 1, page_size: 20, total_pages: 0 },
      "/api/stores": { stores: [], total: 0 },
      "/threads/search": [],
      "/api/optimaval/usage": { tokens: { limit: 100000, window_seconds: 300, used: 0, reserved: 0, remaining: 100000, reset_at: null }, concurrency: { scope: "account", account_active: 0, account_limit: 2, global_active: 0, global_limit: 10 }, limits: { model_calls: 10, tool_calls: 10 }, background_usage: "Included" },
    }; // Mirror public response shapes without a database or provider call.
    if (request.method() !== "OPTIONS" && !(path in responses)) unexpected.push(path); // Never silently accept a submission.
    await route.fulfill({ status: request.method() === "OPTIONS" ? 204 : path in responses ? 200 : 500, headers: { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "GET,POST,OPTIONS" }, contentType: "application/json", body: request.method() === "OPTIONS" ? "" : JSON.stringify(responses[path] ?? {}) }); // Keep all traffic inside this fixture.
  }); // No private environment files or live credentials are used.
  await page.setViewportSize({ width: 1440, height: 900 }); // Start the menu review at the desktop size.
  await page.goto("/optimaval/chat"); // Load the real React application.
  const draft: string = "Which shoes would match this outfit?"; // Reuse one unsent example throughout transfer checks.
  const composer = page.locator(".ov-composer"); // Scope controls to the prompt region.
  const thinking = composer.getByRole("combobox", { name: "Reasoning" }); // Require the moved selector inside the form.
  await expect(thinking).toBeVisible(); // Wait for account restoration and lazy chat startup.
  const originalWidth: number = (await thinking.boundingBox())!.width; // Measure content sizing at the normal font size.
  await thinking.evaluate((element): void => { element.style.fontSize = "22px"; }); // Check that longer rendered labels can expand the box.
  expect((await thinking.boundingBox())!.width).toBeGreaterThan(originalWidth); // Reject a fixed pixel width that clips larger text.
  await thinking.evaluate((element): void => { element.style.removeProperty("font-size"); }); // Restore the actual application style for screenshots.
  await thinking.click(); await page.getByRole("option", { name: "High", exact: true }).click(); // Change only the next conversation preference.
  await page.getByRole("textbox", { name: "Message Optimaval" }).fill(draft); // Keep text intact while using controls.
  await expect(page.getByText("Thinking", { exact: true })).toHaveCount(0); // Remove the separate label from the prompt region.
  await thinking.click(); // Open the centered choice panel with its nonselectable heading.
  await page.screenshot({ path: "agent_workspace/artifacts/composer-reasoning-menu.png" }); // Capture the opened-menu review separately.
  await expect(page.getByRole("listbox", { name: "Reasoning" })).toBeVisible(); // The actual popup must be rendered for visual review.
  await expect(page.getByRole("option")).toHaveText(["Off", "Low", "High", "Max"]); // Preserve the four provider values.
  await page.keyboard.press("Escape"); // Close without changing the selected mode or submitting.
  const budget = composer.getByRole("button", { name: "Agent Budget", exact: true }); // Use the renamed full-page action.
  await expect(budget).toHaveAttribute("type", "button"); // A budget click must never submit the form.
  for (const viewport of [{ width: 1440, height: 900 }, { width: 1024, height: 768 }, { width: 390, height: 844 }]) {
    await page.setViewportSize(viewport); // Re-clamp both resizable surfaces.
    for (const theme of ["light", "dark"]) {
      const toggle = page.getByRole("button", { name: `Switch to ${theme} theme`, exact: true }); // Use normal appearance controls.
      if (await toggle.count()) await toggle.click(); // Avoid reversing the requested theme.
      await expect(page.locator(".ov-conversation-settings").getByRole("combobox", { name: "Reasoning" })).toHaveCount(0); // Remove Thinking from the old settings row.
      await expect(thinking).toHaveText(/^High/); // Preserve the account-scoped preference.
      await expect(thinking).toHaveAttribute("title", "Current mode: High"); // Expose the current choice while showing the selected level in the closed box.
      await expect(page.getByRole("textbox", { name: "Message Optimaval" })).toHaveValue(draft); // Preserve the unsent prompt.
      await expect(composer.getByRole("button", { name: "Send message" })).toBeInViewport(); // Keep Send visible at every size.
      await thinking.click(); // Inspect every opened full-page popup in both palettes.
      const centered: boolean = await page.locator(".ov-reasoning-menu").evaluate((menu): boolean => { // Compare rendered text centers with each row's center.
        return Array.from(menu.querySelectorAll(".ov-reasoning-heading, .ov-reasoning-option")).every((row): boolean => { // Include the heading and all mode words.
          const range: Range = document.createRange(); range.selectNodeContents(row); // Measure text glyphs rather than padded boxes.
          const text: DOMRect = range.getBoundingClientRect(); const box: DOMRect = row.getBoundingClientRect(); // Read actual browser geometry.
          return Math.abs(text.x + text.width / 2 - (box.x + box.width / 2)) < 1; // Require centering within one pixel.
        }); // Every row uses the same center.
      }); // This check fails for the native menu indentation shown in the user's screenshot.
      expect(centered).toBe(true); // Prove heading and levels share the correct horizontal center.
      await page.screenshot({ path: `agent_workspace/artifacts/reasoning-menu-full-${viewport.width}-${theme}.png` }); // Save the visible open menu for human inspection.
      await page.keyboard.press("Escape"); // Cancel without changing settings.
      await budget.focus(); // Inspect visible keyboard focus beside Reasoning.
      await page.screenshot({ path: `agent_workspace/artifacts/composer-full-${viewport.width}-${theme}.png` }); // Keep synthetic visual evidence ignored.
      await budget.press("Enter"); // Open the budget using the keyboard without submitting.
      const panel = page.getByRole("complementary", { name: "Agent Budget", exact: true }); // Use the renamed accessible panel.
      await expect(panel).toBeVisible(); // Require the existing metrics surface.
      await expect(panel).toContainText("100,000"); // Require loaded account counters.
      await expect(budget).toHaveAttribute("aria-expanded", "true"); // Expose toggle state to assistive technology.
      await page.screenshot({ path: `agent_workspace/artifacts/composer-budget-${viewport.width}-${theme}.png` }); // Inspect the responsive budget drawer too.
      await panel.getByRole("button", { name: "Close Agent Budget", exact: true }).click(); // Stop polling and restore the prompt.
      await page.getByRole("link", { name: "Common Days Logo", exact: true }).click(); // Transfer through in-app navigation.
      await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Open the shared compact surface.
      await expect(thinking).toHaveText(/^High/); // Keep Thinking inside the compact composer.

      await expect(page.getByRole("textbox", { name: "Message Optimaval" })).toHaveValue(draft); // Keep the same draft across surfaces.
      await expect(composer.getByRole("button", { name: "Agent Budget", exact: true })).toHaveCount(0); // Budget remains a full-page feature.
      await expect(page.getByRole("combobox", { name: "Conversations" })).toBeVisible(); // Preserve the conversation picker above messages.
      if (viewport.width >= 1024) {
        const divider = page.getByRole("separator", { name: "Resize storefront and chat" }); // Exercise the requested resizable panel.
        await divider.focus(); // Preserve keyboard access to width controls.
        await divider.press("End"); // Review the widest permitted panel.
        await expect(thinking).toBeInViewport(); // Keep the moved control usable after resizing.
        await divider.press("Home"); // Review the narrowest permitted panel.
      } // Mobile uses the existing full-width overlay instead.
      await thinking.click(); // Inspect the actual open popup on every compact viewport.
      await page.screenshot({ path: `agent_workspace/artifacts/reasoning-menu-compact-${viewport.width}-${theme}.png` }); // Capture actual popup text, not an operating-system menu.
      await page.keyboard.press("Escape"); // Preserve the selected level and draft.
      await thinking.focus(); // Include the selector focus treatment in compact screenshots.
      await expect(composer.getByRole("button", { name: "Send message" })).toBeInViewport(); // Keep compact Send visible.
      await page.screenshot({ path: `agent_workspace/artifacts/composer-compact-${viewport.width}-${theme}.png` }); // Save both palettes at all review sizes.
      await expect.poll((): Promise<boolean> => page.evaluate((): boolean => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true); // Reject horizontal page overflow.
      await page.getByRole("link", { name: "Open full Optimaval", exact: true }).click(); // Return without submitting a native run.
    } // Finish both theme reviews.
  } // Finish the responsive matrix.
  await thinking.focus(); // Check normal keyboard adjustment after all transfers.
  await thinking.press("ArrowUp"); // Move High to Low with the combobox keyboard behavior.
  await thinking.press("Enter"); // Confirm the highlighted option without submitting the chat form.
  await expect(thinking).toHaveText(/^Low/); // Keep keyboard operation functional.
  await expect(thinking).toHaveAttribute("title", "Current mode: Low"); // Keep the selected level accurate after keyboard input.
  expect(unexpected).toEqual([]); // No native run, creation, or other write is permitted in this UI review.
  expect(errors).toEqual([]); // Require a clean browser runtime.
}); // Keep this layout-only review independent from real native streaming tests.
