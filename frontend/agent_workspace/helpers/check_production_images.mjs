import { chromium } from "@playwright/test"; // Run only the explicitly authorized production smoke check.
import { fileURLToPath } from "node:url"; // Resolve the synthetic fixture.
import { readFileSync } from "node:fs"; // Read public synthetic pixels only.

const origin = "https://e-commerce-agentic-security.vercel.app"; // Never select an arbitrary deployment.
const browser = await chromium.launch({ channel: "chrome", headless: false }); // Use installed Chrome without changing its user profile.
try { // Close only this owned browser on every outcome.
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } }); // Use a readable desktop surface.
  await page.goto(`${origin}/optimaval/chat`, { waitUntil: "networkidle", timeout: 90000 }); // Open the real full-page chat.
  await page.getByRole("button", { name: "Log in", exact: true }).click(); // Use the existing account dialog.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Keep credentials in memory and the browser only.
  await dialog.locator('input[type="email"]').fill(process.env.IMAGE_SMOKE_EMAIL); // Use this check's synthetic account.
  await dialog.getByPlaceholder("Enter your password").fill(process.env.IMAGE_SMOKE_PASSWORD); // Never print the credential.
  await dialog.locator('button[type="submit"]').click(); // Authenticate through the deployed API.
  await dialog.waitFor({ state: "hidden", timeout: 45000 }); // Account restoration includes real data reads.
  await page.getByRole("textbox", { name: "Message Optimaval" }).waitFor({ state: "visible" }); // Require the deployed composer.
  await page.locator(".ov-composer").evaluate((element, base64) => { // Use the retained drop interaction.
    const transfer = new DataTransfer(); // Carry synthetic pixels only.
    transfer.items.add(new File([Uint8Array.from(atob(base64), (character) => character.charCodeAt(0))], "red-square.png", { type: "image/png" })); // Reuse the public fixture.
    element.dispatchEvent(new DragEvent("drop", { dataTransfer: transfer, bubbles: true, cancelable: true })); // Prepare one attachment.
  }, readFileSync(fileURLToPath(new URL("../fixtures/red-square.png", import.meta.url))).toString("base64")); // Keep image bytes out of logs.
  let runs = 0; // Count new native submissions without retaining payloads.
  page.on("request", (request) => { if (request.method() === "POST" && /\/threads\/[^/]+\/runs\/stream$/.test(new URL(request.url()).pathname)) runs += 1; }); // Detect duplicate submissions.
  await page.getByRole("textbox", { name: "Message Optimaval" }).fill("What color and shape is centered on the white background? Answer in a short sentence."); // Ask a bounded visual question.
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Submit exactly once.
  await page.locator(".ov-message-assistant .ov-markdown").last().waitFor({ state: "visible", timeout: 120000 }); // Wait for a real streamed response.
  await page.waitForFunction(() => { const text = [...document.querySelectorAll(".ov-message-assistant .ov-markdown")].map((node) => node.textContent).join(" ").toLowerCase(); return text.includes("red") && text.includes("square"); }, undefined, { timeout: 120000 }); // Verify image understanding.
  await page.getByRole("button", { name: "Send message", exact: true }).waitFor({ state: "visible", timeout: 45000 }); // Allow final stream and account refresh to settle.
  if (runs !== 1) throw new Error("Unexpected native run count"); // Do not hide duplicate submissions.
  await page.reload({ waitUntil: "networkidle" }); // Read the persisted conversation.
  await page.getByRole("button", { name: "View attached image 1" }).waitFor({ state: "visible", timeout: 45000 }); // Require owned saved thumbnails.
  await page.getByRole("button", { name: "View attached image 1" }).click(); // Check the larger image view.
  await page.getByRole("dialog", { name: "Attached Image" }).waitFor({ state: "visible" }); // Confirm accessible viewing.
  await page.keyboard.press("Escape"); // Restore the conversation.
  if (await page.getByRole("combobox", { name: "Agent security mode" }).count()) throw new Error("Retired mode selector is visible"); // Keep internal graph names outside the UI.
  await page.screenshot({ path: "agent_workspace/artifacts/production-image-full.png" }); // Save synthetic evidence without traces or tokens.
  await page.getByRole("link", { name: "Common Days Logo" }).click(); // Transfer the same account-scoped conversation.
  await page.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Reopen compact chat without another run.
  await page.getByRole("button", { name: "View attached image 1" }).waitFor({ state: "visible" }); // Verify saved images on both surfaces.
  await page.screenshot({ path: "agent_workspace/artifacts/production-image-compact.png" }); // Retain only synthetic visual evidence.
  console.log(JSON.stringify({ passed: true, native_image_runs: runs, recognized_red_square: true, reopened_image: true, compact_history: true, retired_selector_absent: true })); // Report no credentials or account records.
} catch (error) { // Sanitize browser errors that might include private request context.
  console.log(JSON.stringify({ passed: false, failure_type: error.constructor.name, reason: "Production image browser verification did not complete" })); // Keep details in observable UI rather than logging credentials.
  process.exitCode = 1; // Preserve failure for the rollout controller.
} finally { // Reap only this owned browser.
  await browser.close(); // Leave the user's Chrome sessions intact.
} // End explicit production check.
