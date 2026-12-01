import { expect, test, type Page } from "@playwright/test"; // Exercise actual UI and native LangHost requests.

test.beforeEach(async ({ page }): Promise<void> => { // Resolve synthetic coordinates without consuming the provider quota.
  await page.route("**/api/optimaval/location/reverse", async (route): Promise<void> => { await route.fulfill({ json: { address: "Hoàn Kiếm, Hanoi, Vietnam", result_type: "district", distance_metres: 12 } }); }); // Keep the real native LangHost transport below.
}); // End deterministic provider setup.

async function loginSettings(page: Page, role: "customer" | "seller" = "customer"): Promise<void> { // Authenticate from a protected direct link.
  await page.goto("/settings"); // Keep the destination through authentication.
  await expect(page.getByRole("switch")).toHaveCount(0); // Guests cannot access private preferences.
  await page.getByRole("button", { name: "Log In", exact: true }).click(); // Reuse the shared account dialog.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Scope credential controls.
  await dialog.getByRole("button", { name: role, exact: true }).click(); // Select the fixture's account role.
  await dialog.locator('input[type="email"]').fill(`${role}@example.com`); // Use disposable synthetic credentials.
  await dialog.getByPlaceholder("Enter your password").fill("synthetic-test-password"); // Never load operator credentials.
  await dialog.locator('button[type="submit"]').click(); // Submit once.
  await expect(dialog).toHaveCount(0); // Wait for verified login.
  await expect(page).toHaveURL(/\/settings$/); // Sellers also remain on Settings.
} // End login helper.

async function messageLocation(page: Page, text: string): Promise<unknown> { // Observe one real native message.
  const request = page.waitForRequest((value): boolean => value.method() === "POST" && /\/runs\/stream$/.test(new URL(value.url()).pathname)); // Inspect the actual context field.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Use the active full or compact view.
  await composer.fill(text); // Keep the draft visible until accepted.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Never retry writes.
  const payload = (await request).postDataJSON() as { context: { current_location_address: unknown } }; // Read only synthetic context.
  await expect(composer).toHaveValue("", { timeout: 40000 }); // Wait for accepted completion before sending again.
  return payload.context.current_location_address; // Keep assertions independent of model text.
} // End message helper.

test("Settings location consent reaches full and compact chat and six responsive screenshots", async ({ page, context }): Promise<void> => { // Verify explicit permission and shared state.
  await context.grantPermissions(["geolocation"]); // Use Playwright permission emulation.
  await context.setGeolocation({ latitude: 21.0285, longitude: 105.8542, accuracy: 75 }); // Supply synthetic Hanoi coordinates.
  await loginSettings(page); // Direct guest access offers login.
  const toggle = page.getByRole("switch", { name: "Share Location With Optimaval" }); // Test the accessible label.
  await expect(toggle).toHaveAttribute("aria-checked", "false"); // Default to off.
  await toggle.focus(); // Reach the control through the keyboard.
  await page.keyboard.press("Space"); // Opt in deliberately.
  await expect(toggle).toHaveAttribute("aria-checked", "true"); // Require successful acquisition.
  await expect(page.getByText("Hoàn Kiếm, Hanoi, Vietnam", { exact: true })).toBeVisible(); // Require resolved address before appearance review.
  for (const viewport of [{ width: 1440, height: 900 }, { width: 1024, height: 768 }, { width: 390, height: 844 }]) { // Review every requested viewport.
    await page.setViewportSize(viewport); // Check responsive wrapping.
    const launcher = page.getByRole("button", { name: "Open Optimaval chat", exact: true }); // Keep the user-movable launcher in a consistent review position.
    const button = await launcher.boundingBox(); // Use its actual current position after viewport clamping.
    if (!button) throw new Error("The chat launcher is missing."); // Do not silently skip appearance checks.
    await page.mouse.move(button.x + button.width / 2, button.y + button.height / 2); // Start a normal user drag.
    await page.mouse.down(); // Capture the launcher.
    await page.mouse.move(viewport.width - 52, viewport.height - 52, { steps: 8 }); // Place it near the normal bottom-right starting position.
    await page.mouse.up(); // Preserve the storefront without opening chat.
    for (const theme of ["light", "dark"]) { // Capture both site themes.
      if (await page.locator("html").getAttribute("data-theme") !== theme) await page.getByRole("button", { name: /^Switch to .* theme$/ }).click(); // Use the real theme control.
      await expect(toggle).toBeInViewport(); // Keep the switch visible.
      expect(await page.evaluate((): boolean => document.documentElement.scrollWidth > window.innerWidth)).toBe(false); // Reject horizontal overflow.
      await page.screenshot({ path: `agent_workspace/artifacts/geoapify-settings-${viewport.width}-${theme}.png`, fullPage: true }); // Save ignored review evidence.
    } // End theme review.
  } // End viewport review.
  await page.setViewportSize({ width: 1440, height: 900 }); // Restore desktop for the shared-view flow.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Open compact chat from Settings.
  const compactLocation = await messageLocation(page, "Hello with shared location"); // Capture one actual native context.
  expect(compactLocation).toContain("latitude 21.028500");
  expect(compactLocation).toContain("Hoàn Kiếm, Hanoi, Vietnam");
  await expect(page.getByRole("complementary").getByRole("link", { name: "Geoapify", exact: true })).toBeVisible(); // Credit the compact surface.
  await page.screenshot({ path: "agent_workspace/artifacts/geoapify-compact.png", fullPage: true }); // Inspect the added attribution. // Compact chat receives the opted-in fix.
  await page.getByRole("link", { name: "Open full Optimaval", exact: true }).click(); // Preserve the same controller.
  const fullLocation = await messageLocation(page, "Hello from full chat"); // Capture the same shared controller on the full page.
  expect(fullLocation).toContain("accuracy 75 metres");
  expect(fullLocation).toContain("Hoàn Kiếm, Hanoi, Vietnam");
  await expect(page.getByRole("link", { name: "Geoapify", exact: true })).toBeVisible();
  await page.screenshot({ path: "agent_workspace/artifacts/geoapify-full.png", fullPage: true }); // Full chat uses the same precision.
  await page.getByRole("button", { name: "Account", exact: true }).click(); // Open the account menu.
  await page.getByRole("link", { name: "Settings", exact: true }).click(); // Navigate without resetting session consent.
  await expect(toggle).toHaveAttribute("aria-checked", "true"); // Share the same in-memory preference.
  await toggle.click(); // Revoke sharing.
  await expect(toggle).toHaveAttribute("aria-checked", "false"); // Update immediately.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Reopen the compact conversation.
  expect(await messageLocation(page, "Hello without location")).toBeNull(); // Do not send revoked coordinates.
  await expect(page.getByRole("button", { name: "Share location", exact: true })).toHaveCount(0); // Keep old chat controls absent.
  await page.getByRole("button", { name: "Close Optimaval chat", exact: true }).click(); // Return to Settings.
  await toggle.click(); // Re-enable before checking reload isolation.
  await expect(toggle).toHaveAttribute("aria-checked", "true"); // Wait for success.
  await page.reload(); // End the application session.
  await expect(toggle).toHaveAttribute("aria-checked", "false"); // Browser permission does not persist app consent.
}); // End native context and appearance coverage.

test("Settings seller access and denied permission keep sharing off", async ({ page, context }): Promise<void> => { // Cover both account roles and browser denial.
  await context.clearPermissions(); // Start with an undecided browser state.
  await loginSettings(page, "seller"); // Sellers use the same Settings destination.
  await page.evaluate((): void => { Object.defineProperty(navigator, "geolocation", { configurable: true, value: { getCurrentPosition: (_success: PositionCallback, failure: PositionErrorCallback): void => failure({ code: 1 } as GeolocationPositionError) } }); }); // Emulate a deterministic denial without an unattended native prompt.
  const toggle = page.getByRole("switch", { name: "Share Location With Optimaval" }); // Use the same labeled control.
  await toggle.click(); // Request explicitly.
  await expect(toggle).toHaveAttribute("aria-checked", "false"); // Never claim denied access is enabled.
  await expect(page.getByRole("alert")).toContainText("browser's site settings"); // Explain how to change browser permission.
  await page.getByRole("button", { name: "Account", exact: true }).click(); // Confirm Settings is in the seller menu too.
  await expect(page.getByRole("link", { name: "Settings", exact: true })).toBeVisible(); // Expose navigation to both roles.
  await page.getByRole("button", { name: "Log Out", exact: true }).click(); // Clear account-scoped consent.
  await page.goto("/settings"); // Try the protected page again.
  await expect(page.getByRole("switch")).toHaveCount(0); // Do not expose a previous account's preference.
}); // End seller and denial coverage.

test("Settings expired location waits once, preserves the draft, and sends without location on timeout", async ({ page }): Promise<void> => { // Exercise the awaited refresh through real native transport.
  await loginSettings(page); // Start with session sharing off.
  await page.evaluate((): void => { Object.defineProperty(navigator, "geolocation", { configurable: true, value: { getCurrentPosition: (success: PositionCallback): void => success({ coords: { latitude: 21, longitude: 105, accuracy: 50 }, timestamp: Date.now() } as GeolocationPosition) } }); }); // Supply a controlled successful initial fix.
  await page.getByRole("switch", { name: "Share Location With Optimaval" }).click(); // Opt in explicitly.
  await expect(page.getByRole("switch")).toHaveAttribute("aria-checked", "true"); // Require successful initial capture.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Use compact chat without leaving Settings.
  await page.evaluate((): void => { // Expire the fix and hold the next device lookup briefly.
    const actualNow: () => number = Date.now.bind(Date); // Preserve the real clock internally.
    Date.now = (): number => actualNow() + 16 * 60 * 1000; // Expire without waiting fifteen minutes.
    Object.defineProperty(navigator, "geolocation", { configurable: true, value: { getCurrentPosition: (_success: PositionCallback, failure: PositionErrorCallback): void => { window.setTimeout((): void => failure({ code: 3 } as GeolocationPositionError), 700); } } }); // Simulate bounded refresh timeout only.
  }); // Keep this synthetic device behavior scoped to one page.
  let submissions: number = 0; // Detect duplicate runs during preparation.
  page.on("request", (request): void => { if (request.method() === "POST" && /\/runs\/stream$/.test(new URL(request.url()).pathname)) submissions += 1; }); // Count accepted native submissions.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Reuse the visible composer.
  const request = page.waitForRequest((value): boolean => value.method() === "POST" && /\/runs\/stream$/.test(new URL(value.url()).pathname)); // Observe the resulting run.
  await composer.fill("Hello after location expired"); // Prepare a deliberate message.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Start refresh before execution.
  await expect(composer).toHaveValue("Hello after location expired"); // Preserve the draft while waiting.
  await page.keyboard.press("Enter"); // A second keypress must not submit overlapping work.
  const payload = (await request).postDataJSON() as { context: { current_location_address: unknown } }; // Inspect the real native context.
  expect(payload.context.current_location_address).toBeNull(); // Never fall back to expired coordinates.
  await expect(composer).toHaveValue("", { timeout: 40000 }); // Clear only after accepted completion.
  expect(submissions).toBe(1); // Send exactly once despite the refresh failure.
  await page.getByRole("button", { name: "Close Optimaval chat", exact: true }).click(); // Reveal Settings feedback.
  await expect(page.getByRole("alert")).toContainText("timed out"); // Explain the actual device failure.
}); // End awaited-refresh integration coverage.

test("Settings pending address lookup keeps the draft and sends one resolved native run", async ({ page, context }): Promise<void> => { // Exercise geocoding delay through the real chat controller.
  await context.grantPermissions(["geolocation"]); // Avoid an unattended native prompt.
  await context.setGeolocation({ latitude: 21.0285, longitude: 105.8542, accuracy: 75 }); // Use synthetic public coordinates.
  await loginSettings(page); // Start with the ordinary protected Settings route.
  await page.getByRole("switch").click(); // Acquire the initial address.
  await expect(page.getByText("Hoàn Kiếm, Hanoi, Vietnam", { exact: true })).toBeVisible(); // Require successful opt-in.
  let release!: () => void; // Hold only the refresh address request.
  const waiting: Promise<void> = new Promise((resolve): void => { release = resolve; }); // Control provider timing without arbitrary sleeps.
  await page.route("**/api/optimaval/location/reverse", async (route): Promise<void> => { // Override the default synthetic provider response.
    await waiting; // Keep the existing draft pending until released.
    await route.fulfill({ json: { address: "Hoàn Kiếm, Hanoi, Vietnam", result_type: "district", distance_metres: 12 } }); // Complete one normalized result.
  }); // The real native run endpoint remains unmocked.
  await page.evaluate((): void => { // Expire the existing reading and return a newly captured synthetic fix.
    const original: () => number = Date.now.bind(Date); // Preserve the actual clock.
    Date.now = (): number => original() + 16 * 60 * 1000; // Trigger the existing pre-submission refresh.
    Object.defineProperty(navigator, "geolocation", { configurable: true, value: { getCurrentPosition: (success: PositionCallback): void => success({ coords: { latitude: 21.0285, longitude: 105.8542, accuracy: 75 }, timestamp: Date.now() } as GeolocationPosition) } }); // Use fresh device time.
  }); // Movement alone still cannot initiate a lookup.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Keep Settings visible beside compact chat.
  let submissions: number = 0; // Detect duplicate native runs.
  page.on("request", (request): void => { if (/\/runs\/stream$/.test(new URL(request.url()).pathname) && request.method() === "POST") submissions += 1; }); // Count actual transport writes.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Preserve the user's draft during lookup.
  await composer.fill("Hello after resolving my location"); // Use the deterministic provider's normal greeting path.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Start exactly one preparation.
  await expect(page.getByText("Finding Approximate Address…", { exact: true })).toBeVisible(); // Distinguish provider work from browser permission.
  await expect(composer).toHaveValue("Hello after resolving my location"); // Retain the draft while waiting.
  await page.keyboard.press("Enter"); // Attempt an overlapping submission.
  expect(submissions).toBe(0); // Do not send before the readable address is ready.
  const request = page.waitForRequest((value): boolean => value.method() === "POST" && /\/runs\/stream$/.test(new URL(value.url()).pathname)); // Observe the single accepted native request.
  release(); // Complete the address lookup.
  expect((await request).postDataJSON().context.current_location_address).toContain("Hoàn Kiếm, Hanoi, Vietnam"); // Send resolved context on the first attempt.
  await expect(composer).toHaveValue("", { timeout: 40000 }); // Clear only after accepted completion.
  expect(submissions).toBe(1); // Preserve exactly-once user submission.
}); // End pending-address integration coverage.

test("Settings provider quota failure keeps sharing on and sends coordinates only", async ({ page, context }): Promise<void> => { // Keep browser and provider failures distinct.
  await context.grantPermissions(["geolocation"]); // Emulate consented browser access.
  await context.setGeolocation({ latitude: 21.0285, longitude: 105.8542, accuracy: 75 }); // Use no real device data.
  await page.route("**/api/optimaval/location/reverse", async (route): Promise<void> => { await route.fulfill({ status: 503, json: { detail: { code: "location_provider_rate_limit", message: "The address service has reached its request limit. Device coordinates are still available." } } }); }); // Simulate the backend's sanitized quota response.
  await loginSettings(page); // Authenticate normally.
  await page.getByRole("switch").click(); // Enable sharing with a valid device reading.
  await expect(page.getByRole("alert")).toContainText("request limit"); // Explain the provider issue accurately.
  await expect(page.getByRole("switch")).toHaveAttribute("aria-checked", "true"); // Do not revoke successful browser consent.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Exercise fallback with native transport.
  const location = await messageLocation(page, "Hello with coordinates only"); // Submit a deliberate message.
  expect(location).toContain("latitude 21.028500"); expect(location).toContain("Place name unavailable"); // Never invent a readable address.
  expect(location).not.toContain("Hoàn Kiếm"); // Do not reuse a previous result.
}); // End provider failure coverage.
