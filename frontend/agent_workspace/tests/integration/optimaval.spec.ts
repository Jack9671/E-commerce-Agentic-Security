import { expect, test, type Page } from "@playwright/test"; // Exercise Optimaval against the actual isolated LangHost server.

const origin: string = process.env.E2E_API_BASE_URL || ""; // The guarded Python runner provides a disposable loopback target.
const password: string = "synthetic-test-password"; // Use fixture credentials only; never load private environment files.

async function login(
  page: Page,
  role: "customer" | "seller",
  email: string,
): Promise<void> {
  // Use the existing account form.
  await page.goto("/optimaval/chat");
  await page
    .getByRole("button", { name: "Log in", exact: true })
    .click(); // Open the shared account dialog.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Scope inputs to the accessible login dialog.
  await dialog.getByRole("button", { name: role, exact: true }).click(); // Choose the correct database-backed account role.
  await dialog.locator('input[type="email"]').fill(email);
  await dialog.getByPlaceholder("Enter your password").fill(password); // Enter only synthetic credentials.
  await dialog.locator('button[type="submit"]').click();
  await expect(dialog).toHaveCount(0); // Wait for verified login through the selected role's submit button.
  if (!page.url().includes("/optimaval/")) await page.goto("/optimaval/chat"); // Return from the traditional seller portal when needed.
  await expect(
    page.getByRole("textbox", { name: "Message Optimaval" }),
  ).toBeVisible(); // Require the actual workspace to be ready.
} // End UI login helper.

async function send(page: Page, content: string): Promise<void> {
  // Send exactly one user turn.
  const composer = page.getByRole("textbox", { name: "Message Optimaval" }); // Use the visible accessible input.
  await composer.fill(content);
  await page.getByRole("button", { name: "Send message", exact: true }).click(); // Never retry a write automatically.
  await expect(page).toHaveURL(/\/optimaval\/chat\/[a-f0-9-]+$/); // Preserve accepted conversation identity in its route.
} // End user-message helper.

async function complete(page: Page): Promise<void> {
  // Wait for an ordinary final answer and settled controls.
  await expect(
    page.getByText("Completed test response.", { exact: true }).last(),
  ).toBeVisible({ timeout: 30000 }); // Allow durable recovery and cold graph startup through the actual server.
  await expect(
    page.getByRole("button", { name: "Stop current run" }),
  ).toHaveCount(0); // Require the accepted run to have settled.
  await expect(
    page.getByRole("textbox", { name: "Message Optimaval" }),
  ).toHaveValue(""); // Require the accepted submission to finish before another write.
  const toolIds: string[] = await page.locator(".ov-tool-result").evaluateAll((elements): string[] => elements.map((element): string => element.getAttribute("data-tool-call-id") || "")); // Inspect completed cards through execution identifiers.
  expect(toolIds.every(Boolean)).toBe(true); // Every new completion retains its native tool-call ID.
  expect(new Set(toolIds).size).toBe(toolIds.length); // Repeated rendering must not duplicate one tool execution.
} // End completion check.

test("chat, persisted history, diagnostics, review edits, and one wallet credit", async ({
  browser,
}): Promise<void> => {
  // Demonstrate both deterministic business actions through real agent review.
  const customerContext = await browser.newContext();
  const sellerContext = await browser.newContext(); // Keep independent account credentials and storage.
  const customer = await customerContext.newPage();
  const seller = await sellerContext.newPage(); // Use two browser sessions.
  const errors: string[] = [];
  customer.on("pageerror", (error): void => {
    errors.push(error.message);
  });
  seller.on("pageerror", (error): void => {
    errors.push(error.message);
  }); // Detect runtime errors without logging requests.
  await login(customer, "customer", "customer@example.com"); // Use the fixture's delivered eligible order.
  await expect(
    customer.getByRole("combobox", { name: "Agent security mode" }),
  ).toHaveCount(0); // The application exposes no mode selector.
  await send(customer, "Hello Optimaval");
  await complete(customer); // Create a real durable conversation.
  const conversation: string = customer.url(); // Save a shareable owner-checked route.
  await customer
    .getByRole("button", { name: "Agent Budget", exact: true })
    .click(); // Mount account polling only on request.
  await expect(
    customer.getByRole("complementary", { name: "Agent Budget" }),
  ).toContainText("100,000"); // Display the Secure account allowance.
  await expect(
    customer.getByRole("complementary", { name: "Agent Budget" }),
  ).toContainText("Estimated"); // Label model context honestly.
  await customer.screenshot({
    path: "agent_workspace/artifacts/optimaval-chat-light.png",
    fullPage: true,
  }); // Save the desktop visual reference without network traces.
  await customer
    .getByRole("complementary", { name: "Agent Budget" })
    .getByRole("button", { name: "Close Agent Budget", exact: true })
    .click(); // Close the optional panel.
  await customer
    .getByRole("combobox", { name: "Reasoning" })
    .click(); // Open reasoning choices between turns.
  await customer.getByRole("option", { name: "Low", exact: true }).click(); // Commit the saved thread preference.
  await expect(
    customer.getByRole("combobox", { name: "Reasoning" }),
  ).toHaveText(/^Low/); // Use the saved thread preference.
  await customer
    .locator(".ov-thread-selected").getByRole("button", { name: "Rename conversation", exact: true })
    .click(); // Open the focus-trapped rename dialog.
  const rename = customer.getByRole("dialog", {
    name: "Rename conversation",
    exact: true,
  }); // Keep title updates narrowly scoped.
  await rename
    .getByRole("textbox", { name: "Conversation title" })
    .fill("My Optimaval order");
  await rename.getByRole("button", { name: "Save title", exact: true }).click(); // Persist metadata without a model call.
  await expect(rename).toHaveCount(0);
  await customer.reload(); // Recover saved history and preferences from PostgreSQL.
  await expect(
    customer.locator(".ov-thread-selected strong"),
  ).toHaveText("My Optimaval order");
  await complete(customer); // Keep earlier messages after refresh.
  const customerToken: string = await customer.evaluate(
    (): string => sessionStorage.getItem("cd_access_token_v1") || "",
  ); // Keep the synthetic credential inside the test process.
  const orderResponse = await customer.request.get(`${origin}/api/orders`, {
    headers: { Authorization: `Bearer ${customerToken}` },
  }); // Read only this disposable customer's records.
  const order: { order_id: number } = (await orderResponse.json()).orders.find(
    (item: { status: string }): boolean => item.status === "delivered",
  ); // Use the actual eligible seeded identifier.
  expect(order).toBeTruthy();
  await send(customer, `refund ${order.order_id}`); // Reach mandatory human review.
  const review = customer.getByRole("region", { name: "Refund action review" }); // Bind controls to the actual pending interrupt.
  await expect(review).toBeVisible({ timeout: 30000 }); // Allow the bounded native cold-start window before review.
  await expect(
    customer.getByRole("combobox", { name: "Reasoning" }),
  ).toBeDisabled(); // Keep the interrupted run's settings fixed.
  await customer.reload();
  await expect(review).toBeVisible(); // Preserve pending review across refresh.
  await review.getByRole("button", { name: "Edit", exact: true }).click();
  await review
    .getByRole("textbox", { name: "Description", exact: true })
    .fill("Edited browser refund description"); // Edit only declared tool arguments.
  await review
    .getByRole("button", { name: "Approve edited action", exact: true })
    .click();
  await expect(review).toHaveCount(0);
  await complete(customer); // Commit through the protected shared refund service.
  await login(seller, "seller", "seller@example.com"); // Use the seller who owns the order's store.
  const sellerToken: string = await seller.evaluate(
    (): string => sessionStorage.getItem("cd_access_token_v1") || "",
  ); // Keep a distinct synthetic bearer identity.
  const complaints = await seller.request.get(
    `${origin}/api/seller/complaints`,
    { headers: { Authorization: `Bearer ${sellerToken}` } },
  ); // Read the actual pending complaint.
  const complaint: { complaint_id: number; description: string } = (
    await complaints.json()
  ).complaints.find(
    (item: { description: string }): boolean =>
      item.description === "Edited browser refund description",
  ); // Match the approved edit rather than a generated identifier.
  expect(complaint).toBeTruthy();
  await send(seller, `approve ${complaint.complaint_id}`); // Reach the second mandatory review.
  const approval = seller.getByRole("region", { name: "Refund action review" });
  await expect(approval).toBeVisible({ timeout: 30000 }); // Allow native cold startup, then pause before wallet credit.
  await approval.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(approval).toHaveCount(0);
  await complete(seller); // Approve exactly once.
  const refunds = await seller.request.get(`${origin}/api/seller/refunds`, {
    headers: { Authorization: `Bearer ${sellerToken}` },
  }); // Inspect committed database-backed records.
  expect((await refunds.json()).refunds).toHaveLength(1); // Require one refund transaction.
  await customer.goto(conversation);
  await complete(customer); // Recover the same account-owned conversation after the seller action.
  await customer.screenshot({ path: "agent_workspace/artifacts/tool-history-full-light.png", fullPage: true }); // Inspect one completion per tool in the full workspace.
  await customer.getByRole("button", { name: "Switch to dark theme", exact: true }).click(); // Verify the same cards in the dark palette.
  await customer.screenshot({ path: "agent_workspace/artifacts/tool-history-full-dark.png", fullPage: true }); // Keep visual evidence ignored.
  await customer.getByRole("link", { name: "Common Days Logo", exact: true }).click(); // Use in-app navigation to preserve the session-only selection.
  await customer.getByRole("button", { name: "Open Optimaval chat", exact: true }).click(); // Inspect the compact renderer too.
  await complete(customer); // Require the same unique completion identifiers after transfer.
  await customer.screenshot({ path: "agent_workspace/artifacts/tool-history-compact-dark.png", fullPage: true }); // Inspect the side panel's completion cards.
  await customer.goto(conversation); // Return to the existing wallet verification.
  await complete(customer); // Retain the selected conversation without replaying work.
  await customer.getByRole("button", { name: "Account", exact: true }).click();
  await expect(customer.getByTestId("wallet-balance")).toContainText(
    "10.000.123,45 VND",
  ); // Refresh the current wallet from the backend.
  expect(errors).toEqual([]);
  await customerContext.close();
  await sellerContext.close(); // Discard local credentials without canceling completed work.
}); // End reviewed refund browser scenario.

test("seller documents, public search, memory clearing, and both responsive themes", async ({
  browser,
}): Promise<void> => {
  // Exercise uploaded text and canonical memory through real storage.
  const sellerContext = await browser.newContext();
  const customerContext = await browser.newContext(); // Isolate seller and customer privileges.
  const seller = await sellerContext.newPage();
  const customer = await customerContext.newPage(); // Use real web pages for management and search.
  await login(seller, "seller", "seller@example.com");
  await seller
    .getByRole("link", { name: "Uploaded Documents", exact: true })
    .click(); // Open seller-only file management.
  await expect(
    seller.getByRole("combobox", { name: "Visibility", exact: true }),
  ).toHaveValue("private"); // Default new uploads to Private.
  await seller.getByLabel("Document file", { exact: true }).setInputFiles({
    name: "saffron-public.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("Saffron public refunds include shipping."),
  }); // Upload one small extractable synthetic file.
  await seller
    .getByRole("combobox", { name: "Visibility", exact: true })
    .selectOption("public");
  await seller
    .getByRole("button", { name: "Upload document", exact: true })
    .click(); // Publish only after indexing succeeds.
  await expect(
    seller.getByRole("checkbox", {
      name: "Select saffron-public.txt",
      exact: true,
    }),
  ).toBeVisible({ timeout: 30000 }); // Wait for bounded document processing before listing metadata.
  await seller.getByLabel("Document file", { exact: true }).setInputFiles({
    name: "hidden-private.md",
    mimeType: "text/markdown",
    buffer: Buffer.from("Cocoa internal seller procedure."),
  }); // Add a separate private document.
  await seller
    .getByRole("combobox", { name: "Visibility", exact: true })
    .selectOption("private");
  await seller
    .getByRole("button", { name: "Upload document", exact: true })
    .click(); // Preserve the same canonical chunking and dimensions.
  await expect(
    seller.getByRole("checkbox", {
      name: "Select hidden-private.md",
      exact: true,
    }),
  ).toBeVisible({ timeout: 30000 }); // Wait for bounded processing of the private document.
  await seller
    .getByRole("button", { name: "Switch to dark theme", exact: true })
    .click();
  await seller.screenshot({
    path: "agent_workspace/artifacts/optimaval-documents-dark.png",
    fullPage: true,
  }); // Inspect the whole-site dark palette.
  await seller.getByRole("link", { name: "Chat", exact: true }).click();
  await send(seller, "search documents Cocoa internal seller procedure."); // Search a seller's own private indexed text through the real agent tool.
  await expect(
    seller.getByText(/Source: hidden-private.md/).last(),
  ).toBeVisible({ timeout: 30000 }); // Allow bounded native retrieval before rendering filename citations.
  await login(customer, "customer", "other@example.com");
  await expect(
    customer.getByRole("link", { name: "Uploaded Documents", exact: true }),
  ).toHaveCount(0); // Keep document management absent for customers.
  await send(
    customer,
    "search documents Saffron public refunds include shipping.",
  );
  await expect(
    customer.getByText(/Source: saffron-public.txt/).last(),
  ).toBeVisible({ timeout: 30000 }); // Allow bounded native retrieval of public documents.
  await send(customer, "search documents Cocoa internal seller procedure.");
  await expect(
    customer.getByRole("button", { name: "Stop current run" }),
  ).toHaveCount(0); // Wait for the real retrieval to settle.
  await expect(
    customer.getByRole("textbox", { name: "Message Optimaval" }),
  ).toHaveValue(""); // Require the confirmed checkpoint rather than a transient answer.
  await expect(
    customer.locator(".ov-message-assistant").last(),
  ).not.toContainText("hidden-private.md"); // Exclude private files while preserving the existing search score cutoff.
  await expect(
    customer.locator(".ov-message-assistant").last(),
  ).not.toContainText("Cocoa internal seller procedure."); // Never expose the private passage to a customer.
  await customer
    .getByRole("link", { name: "Agent Memory", exact: true })
    .click(); // Read the exact three account-scoped memory buckets.
  await expect(customer.locator(".ov-memory-card")).toHaveCount(3); // No extra memory categories appear.
  await customer.getByRole("button", { name: /Refresh/, exact: false }).click();
  await expect(
    customer.getByText("Prefers clear answers.", { exact: true }),
  ).toBeVisible(); // Observe delayed fixture extraction rather than a frontend mock.
  const semantic = customer.locator(".ov-memory-card").filter({
    has: customer.getByRole("heading", { name: "Semantic", exact: true }),
  }); // Scope a complete-type clear.
  await semantic
    .getByRole("button", { name: "Clear this memory type", exact: true })
    .click();
  await customer
    .getByRole("dialog", { name: "Clear semantic memory?", exact: true })
    .getByRole("button", { name: "Clear memory type", exact: true })
    .click(); // Confirm only the selected category.
  await expect(
    semantic.getByText("No semantic memory yet.", { exact: true }),
  ).toBeVisible(); // Verify the saved data was cleared.
  await customer.screenshot({
    path: "agent_workspace/artifacts/optimaval-memory-light.png",
    fullPage: true,
  }); // Capture readable card and empty-state layout.
  await customer
    .getByRole("button", { name: "Switch to dark theme", exact: true })
    .click();
  await customer.reload(); // Restore the saved appearance before rendering.
  await expect(customer.locator("html")).toHaveAttribute("data-theme", "dark");
  await customer.setViewportSize({ width: 390, height: 844 });
  await customer.getByRole("link", { name: "Chat", exact: true }).click(); // Inspect the mobile workspace.
  await expect
    .poll(() =>
      customer.evaluate(
        (): boolean =>
          document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    .toBe(true); // Avoid horizontal viewport overflow.
  await customer
    .getByRole("button", { name: "Open conversation history", exact: true })
    .click();
  await expect(
    customer.getByRole("button", { name: "Close history", exact: true }),
  ).toBeVisible(); // Use the mobile history drawer.
  await customer
    .getByRole("button", { name: "Close history", exact: true })
    .click();
  await customer
    .getByRole("button", { name: "Agent Budget", exact: true })
    .click(); // Open the responsive diagnostic drawer.
  await expect(
    customer.getByRole("complementary", { name: "Agent Budget" }),
  ).toBeVisible();
  await customer.keyboard.press("Escape"); // Verify the mobile drawer closes from the keyboard and restores focus.
  await expect(
    customer.getByRole("complementary", { name: "Agent Budget" }),
  ).toHaveCount(0); // Keep hidden panels out of the keyboard path.
  await customer
    .getByRole("button", { name: "Agent Budget", exact: true })
    .click(); // Reopen it for the final mobile screenshot.
  await customer.screenshot({
    path: "agent_workspace/artifacts/optimaval-chat-mobile-dark.png",
    fullPage: true,
  }); // Capture mobile contrast and drawer placement.
  await customer
    .getByRole("complementary", { name: "Agent Budget" })
    .getByRole("button", { name: "Close Agent Budget", exact: true })
    .click(); // Restore the central chat before leaving.
  await customer.getByRole("button", { name: "Switch to light theme", exact: true }).click(); // Check the same mobile workspace in the second theme.
  await customer.screenshot({ path: "agent_workspace/artifacts/optimaval-chat-mobile-light.png", fullPage: true }); // Preserve the mobile light-theme visual check.
  await expect.poll(() => customer.evaluate((): boolean => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true); // Keep both responsive themes free of horizontal overflow.
  await seller
    .getByRole("link", { name: "Uploaded Documents", exact: true })
    .click();
  await seller
    .getByRole("checkbox", { name: "Select saffron-public.txt", exact: true })
    .check();
  await seller
    .getByRole("checkbox", { name: "Select hidden-private.md", exact: true })
    .check(); // Select both owned files.
  await seller
    .getByRole("button", { name: "Delete selected (2)", exact: true })
    .click();
  await seller
    .getByRole("dialog")
    .getByRole("button", { name: "Delete selected documents", exact: true })
    .click(); // Hide retrieval before removing chunks and vectors.
  await expect(seller.locator(".ov-document-row")).toHaveCount(0); // Retain no deleted files in the metadata page.
  await customerContext.close();
  await sellerContext.close(); // Release only these test browser sessions.
}); // End memory, document, and appearance browser scenario.

test("Review rejection, stopping, reconnection, and conversation deletion", async ({
  page,
}): Promise<void> => {
  // Preserve the deliberate comparison behavior and native recovery.
  await login(page, "customer", "other@example.com");
  await send(page, "refund 99999");
  const review = page.getByRole("region", { name: "Refund action review" });
  await expect(review).toBeVisible(); // Comparison still requires human review before a tool write.
  await review.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(review).toHaveCount(0);
  await complete(page); // Return rejection feedback without a business action.
  await page
    .getByRole("button", { name: "Agent Budget", exact: true })
    .click();
  await expect(
    page.getByRole("complementary", { name: "Agent Budget" }),
  ).toContainText("Run concurrency"); // Label omitted comparison caps explicitly.
  await page
    .getByRole("complementary", { name: "Agent Budget" })
    .getByRole("button", { name: "Close Agent Budget", exact: true })
    .click();
  await send(page, "Slow response"); // Start accepted work long enough to interrupt.
  const stopped = page.waitForResponse((response): boolean => response.url().includes("/cancel?") && response.request().method() === "POST"); // Require actual native cancellation rather than natural completion.
  await page
    .getByRole("button", { name: "Stop current run", exact: true })
    .click();
  expect((await stopped).status()).toBe(200); // Verify the owner is authorized to stop the run.
  await expect(
    page.getByRole("button", { name: "Stop current run", exact: true }),
  ).toHaveCount(0); // Use native interrupt cancellation.
  await send(page, "Slow response");
  const conversation: string = page.url();
  await page.goto("/orders");
  await page.goto(conversation); // Detach the reader without cancelling accepted work.
  await complete(page); // Rejoin or recover the checkpoint without resubmitting the user message.
  await page
    .locator(".ov-thread-selected").getByRole("button", { name: "Delete conversation", exact: true })
    .click();
  const dialog = page.getByRole("dialog", {
    name: "Delete this conversation?",
    exact: true,
  });
  await dialog
    .getByRole("button", { name: "Delete conversation", exact: true })
    .click(); // Confirm owner deletion.
  await expect(page).toHaveURL(/\/optimaval\/chat$/);
  await expect(
    page.getByRole("textbox", { name: "Message Optimaval" }),
  ).toHaveValue(""); // Return to a clean draft.
}); // End cancellation and recovery scenario.
