import { expect, test, type APIRequestContext, type Page } from "@playwright/test"; // Verify real UI and API behavior on the guarded local server.

const origin: string = process.env.E2E_API_BASE_URL || ""; // The Python fixture supplies only its disposable backend.
const password: string = "PolicyBrowserPassword42!"; // Use public synthetic test credentials only.
type Credentials = { email: string; token: string }; // Retain tokens in process memory only.
async function register(api: APIRequestContext, role: "customer" | "seller", suffix: string): Promise<Credentials> { // Prepare independent accounts without changing shared browser fixtures.
  const email: string = `${role}-policy-${suffix}@example.com`; // Use a unique account per scenario.
  const response = await api.post(`${origin}/api/auth/${role}/register`, { data: { name: "Policy Browser", email, password, ...(role === "seller" ? { store_name: "Policy Store" } : {}) } }); // Use the real registration transaction.
  expect(response.status()).toBe(201); // Require actual account creation.
  return { email, token: (await response.json()).access_token }; // Never print bearer values.
} // End account preparation.
async function login(page: Page, role: "customer" | "seller", email: string): Promise<void> { // Use the real shared account dialog.
  await page.goto("/optimaval/chat"); // Start without an authenticated account.
  await page.getByRole("button", { name: "Log in", exact: true }).click(); // Open the website login.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Scope credential controls.
  await dialog.getByRole("button", { name: role, exact: true }).click(); // Choose the database-backed portal.
  await dialog.locator('input[type="email"]').fill(email); // Enter a synthetic email.
  await dialog.getByPlaceholder("Enter your password").fill(password); // Keep the same synthetic password convention.
  await dialog.locator('button[type="submit"]').click(); // Authenticate exactly once.
  await expect(dialog).toHaveCount(0); // Wait for verified account restoration.
} // End UI authentication.

test("non-refund forms accept pending orders and finalized reviews while refunds stay filtered", async ({ browser, request }): Promise<void> => { // Check the complete changed traditional workflow.
  const suffix: string = String(Date.now()); // Avoid collisions with other disposable tests.
  const customer: Credentials = await register(request, "customer", suffix); // Own the test order.
  const seller: Credentials = await register(request, "seller", suffix); // Own its store.
  const customerHeaders: Record<string, string> = { Authorization: `Bearer ${customer.token}` }; // Keep authentication server verified.
  const sellerHeaders: Record<string, string> = { Authorization: `Bearer ${seller.token}` }; // Never send actor identifiers in forms.
  const item = await request.post(`${origin}/api/seller/items`, { headers: sellerHeaders, data: { name: "Cotton Tee Policy", current_price_vnd: "100000.00", stock_quantity: 3, image_url: null } }); // Create real stock.
  expect(item.status()).toBe(201); // Require successful inventory creation.
  const pending = await request.post(`${origin}/api/orders`, { headers: customerHeaders, data: { receiver_name: "Policy Customer", receiver_phone: "0901234567", delivery_address: "Test street", items: [{ item_id: (await item.json()).item_id, quantity: 1 }] } }); // Leave the order unpaid.
  expect(pending.status()).toBe(201); // Use actual reservation and total calculation.
  const orderId: number = (await pending.json()).order_id; // Retain the persisted identifier.
  const customerContext = await browser.newContext(); // Isolate customer browser state.
  const sellerContext = await browser.newContext(); // Keep the seller token in a separate session.
  const customerPage = await customerContext.newPage(); // Open the traditional customer flow.
  const sellerPage = await sellerContext.newPage(); // Open the traditional seller flow.
  await login(customerPage, "customer", customer.email); // Authenticate through the actual UI.
  await customerPage.goto("/orders"); // Inspect the unpaid order.
  await customerPage.getByRole("button", { name: "Make a Complaint", exact: true }).click(); // Reach a complaint from pending status.
  await expect(customerPage.getByLabel("Select Order *")).toHaveValue(String(orderId)); // Default an ineligible refund target to delivery.
  await customerPage.locator('form button').filter({ hasText: /^Refund$/ }).click(); // Choose the restricted type while no refund is eligible.
  await expect(customerPage.getByRole("button", { name: "SUBMIT REQUEST", exact: true })).toBeDisabled(); // Do not retain a stale pending refund selection.
  await customerPage.locator('form button').filter({ hasText: /^Delivery$/ }).click(); // Keep type switching available in the empty state.
  await customerPage.getByPlaceholder("Describe the issue with your order...").fill("Delivery question before payment"); // Submit a required description.
  await customerPage.getByRole("button", { name: "SUBMIT REQUEST", exact: true }).click(); // Create the non-refund complaint without model calls.
  await expect(customerPage.getByPlaceholder("Describe the issue with your order...")).toHaveCount(0); // Close only after the transaction commits.
  const listed = await request.get(`${origin}/api/complaints`, { headers: customerHeaders }); // Inspect the committed delivery complaint.
  const complaintId: number = (await listed.json()).complaints[0].complaint_id; // Use its real identifier for assertions.
  await login(sellerPage, "seller", seller.email); // Restore the owning store through login.
  await sellerPage.goto("/seller"); // Load actual seller datasets.
  await sellerPage.getByRole("button", { name: "Complaints (1)", exact: true }).click(); // Open the non-refund review controls.
  await sellerPage.getByRole("button", { name: "Approve", exact: true }).click(); // Approve without a wallet operation.
  await expect(sellerPage.getByText("approved", { exact: true })).toBeVisible(); // Match the saved text rather than CSS capitalization.
  await sellerPage.getByRole("button", { name: "Reject", exact: true }).click(); // A finalized non-refund remains revisable.
  await expect(sellerPage.getByText("rejected", { exact: true })).toBeVisible(); // Last committed decision wins.
  const reviewed = await request.get(`${origin}/api/complaints/${complaintId}`, { headers: customerHeaders }); // Read through owner-scoped details.
  expect((await reviewed.json()).refund_transaction).toBeNull(); // Non-refund review creates no refund record.
  await customerPage.goto("/orders"); // Reload the order after its complaint transition.
  await expect(customerPage.getByText("Delivered (Complaint)", { exact: true })).toBeVisible(); // Preserve the selected status transition.
  await customerPage.getByRole("button", { name: "Make a Complaint", exact: true }).click(); // Now the same order meets the three refund conditions.
  await expect(customerPage.getByLabel("Select Order *")).toHaveValue(String(orderId)); // Include delivered_complaint in refund choices.
  await customerPage.getByPlaceholder("Describe the issue with your order...").fill("Requested refund after complaint"); // Use the explicitly selected unpaid-order behavior.
  await customerPage.getByRole("button", { name: "SUBMIT REQUEST", exact: true }).click(); // Create one active refund.
  await expect(customerPage.getByPlaceholder("Describe the issue with your order...")).toHaveCount(0); // Await committed creation.
  await customerPage.getByRole("button", { name: "+ SUBMIT COMPLAINT / REFUND", exact: true }).click(); // Reopen default refund selection.
  await expect(customerPage.getByRole("button", { name: "SUBMIT REQUEST", exact: true })).toBeDisabled(); // Exclude the pending active refund.
  await customerPage.locator('form button').filter({ hasText: /^Others$/ }).click(); // Keep all owned orders available to other complaints.
  await expect(customerPage.getByLabel("Select Order *")).toHaveValue(String(orderId)); // Do not copy the refund duplicate rule to other types.
  await customerPage.screenshot({ path: "agent_workspace/artifacts/complaint-policy-form.png", fullPage: true }); // Capture the changed form for visual inspection.
  await sellerPage.screenshot({ path: "agent_workspace/artifacts/complaint-policy-review.png", fullPage: true }); // Capture retained non-refund review controls.
  await customerContext.close(); await sellerContext.close(); // Discard only these browser sessions.
}); // End non-refund and refund selection flow.

test("full refund policy denials survive reviewed edits and conversation refresh", async ({ browser, request }): Promise<void> => { // Verify both policy descriptions through real LangHost graphs.
  const suffix: string = `denial-${Date.now()}`; // Create isolated account credentials.
  for (const role of ["customer", "seller"] as const) { // Exercise both deterministic tools.
    const credentials: Credentials = await register(request, role, suffix); // Keep graph tests independent of fixture wallets.
    const context = await browser.newContext(); // Isolate each role's conversation history.
    const page = await context.newPage(); // Render actual persisted tool cards.
    await login(page, role, credentials.email); // Use the shared authentication UI.
    await page.goto("/optimaval/chat"); // Return from the seller portal when applicable.
    await page.getByRole("textbox", { name: "Message Optimaval" }).fill(role === "customer" ? "refund 999999998" : "approve 999999998"); // Let the deterministic model propose a nonexistent target.
    await page.getByRole("button", { name: "Send message", exact: true }).click(); // Accept one native run.
    const review = page.getByRole("region", { name: "Refund action review" }); // Require mandatory review before execution.
    await expect(review).toBeVisible({ timeout: 30000 }); // Allow cold graph compilation and skill disclosure before the exact saved interrupt.
    await review.getByRole("button", { name: "Edit", exact: true }).click(); // Prove the final edited arguments receive policy checks.
    await review.getByLabel(role === "customer" ? "Order ID" : "Complaint ID", { exact: true }).fill("999999999"); // Edit only a declared tool field.
    await review.getByRole("button", { name: "Approve edited action", exact: true }).click(); // Resume the existing reviewed action.
    await expect(review).toHaveCount(0); // Complete without a second decision.
    const policy: string = role === "customer" ? "Violating POL-RF-001: The following business action tool request_customer_refund() is only executed if the order 1) belongs to the customer and 2) has 0 pending or approved refund complaint and 3) has delivered or delivered_complaint status." : "Violating POL-RF-002: The following business action tool approve_customer_refund_complaint() is only executed if the complaint belongs to the seller and has pending status."; // Verify persistence of the unchanged current policy; its older wording expectation remains recorded in the backend baseline test.
    const card = page.locator(".ov-tool-result.ov-tool-failed").last(); // Keep the exact failure separate from the assistant's final answer.
    await expect(card).toBeVisible(); // Require a persisted named tool failure.
    await card.getByText("Action result", { exact: true }).click(); // Expand the existing error details.
    await expect(card.locator("pre")).toContainText(policy); // Retain the framework's review-edit note and the complete exact policy description.
    await page.reload(); // Recover the checkpointed display history.
    const recovered = page.locator(".ov-tool-result.ov-tool-failed").last(); // Find the same saved business action.
    await recovered.getByText("Action result", { exact: true }).click(); // Reopen details after refresh.
    await expect(recovered.locator("pre")).toContainText(policy); // Preserve both the review note and exact policy description after refresh.
    if (role === "customer") await page.screenshot({ path: "agent_workspace/artifacts/refund-policy-denial.png", fullPage: true }); // Capture readable persisted policy text.
    await context.close(); // Accepted work is already settled.
  } // End both role-specific policies.
}); // End policy display persistence check.
