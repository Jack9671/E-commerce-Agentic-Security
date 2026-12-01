import { expect, test, type Page } from "@playwright/test"; // Exercise the real browser against actual LangHost routes.

const password = "BrowserTestPassword42!"; // Public synthetic credentials for disposable accounts only.
async function openAccount(page: Page): Promise<void> { await page.getByRole("button", { name: "Account", exact: true }).click(); } // Use the accessible click behavior even when the pointer has not moved.
async function register(page: Page, role: "customer" | "seller", suffix: string): Promise<void> { // Register through the actual UI.
  await page.goto("/"); await openAccount(page); await page.getByRole("button", { name: "Log in / Register", exact: true }).click(); // Open the existing dialog.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Scope credential fields to their dialog.
  await dialog.getByRole("button", { name: "Register", exact: true }).click(); await dialog.getByRole("button", { name: role, exact: true }).click(); // Choose the registration portal.
  await dialog.getByPlaceholder("Nguyen Van A").fill(`Browser ${role}`); // Enter a synthetic display name.
  if (role === "seller") await dialog.getByPlaceholder("Common Days Official Shop").fill(`Browser Store ${suffix}`); // Create a new store rather than claiming one.
  await dialog.getByPlaceholder("Enter your email").fill(`${role}-${suffix}@example.com`); await dialog.getByPlaceholder("Minimum 8 characters").fill(password); // Enter real registration credentials.
  await dialog.getByRole("button", { name: role === "seller" ? "REGISTER AS SELLER" : "REGISTER", exact: true }).click(); // Submit one registration.
  await expect(dialog).toHaveCount(0); await expect(page.getByText("Loading account records...", { exact: true })).toHaveCount(0); // Wait for backend-backed account data.
} // End UI registration helper.
async function walletBalance(page: Page, amount: string): Promise<void> { await openAccount(page); await expect(page.getByTestId("wallet-balance")).toContainText(amount); await page.getByRole("heading").first().click(); } // Inspect the actual profile without reading tokens.

test("customer pays, seller delivers, and approved refund restores the wallet", async ({ browser }): Promise<void> => { // Reuse the agreed 130,000 VND order example.
  const suffix: string = `${Date.now()}`; // Avoid collisions with other disposable test accounts.
  const customerContext = await browser.newContext(); const sellerContext = await browser.newContext(); // Keep tokens and private records isolated.
  const customer = await customerContext.newPage(); const seller = await sellerContext.newPage(); // Simulate independent users.
  const errors: string[] = []; customer.on("pageerror", (error) => errors.push(error.message)); seller.on("pageerror", (error) => errors.push(error.message)); // Catch runtime regressions without logging request headers.
  await customer.route("https://34tinhthanh.com/**", (route) => route.fulfill({ status: 503, body: "" })); // Test the existing manual-address fallback; never mock backend endpoints.
  await register(customer, "customer", suffix); await customer.goto("/cart"); await expect(customer.getByText("Your cart is empty.")).toBeVisible(); // Start with an empty real cart.
  await walletBalance(customer, "10.000.000 VND"); // Verify the server-managed registration balance.
  await register(seller, "seller", suffix); await seller.getByRole("button", { name: "+ ADD NEW ITEM", exact: true }).click(); // Create actual inventory.
  await seller.getByPlaceholder("Cotton Tee S14-1").fill(`Cotton Tee Browser ${suffix}`); // Use a canonical classification prefix.
  await seller.locator('form input[type="number"]').nth(0).fill("100000"); await seller.locator('form input[type="number"]').nth(1).fill("5"); // Define real price and stock.
  await seller.getByRole("button", { name: "ADD ITEM", exact: true }).click(); await expect(seller.getByPlaceholder("Cotton Tee S14-1")).toHaveCount(0); // Wait for the committed item.
  await customer.goto(`/products?q=${encodeURIComponent(`Cotton Tee Browser ${suffix}`)}`); // Search through the public catalog API.
  await customer.getByRole("button", { name: `View Cotton Tee Browser ${suffix}`, exact: true }).click(); // Load fresh item details.
  await expect(customer.getByText("Select Size", { exact: true })).toHaveCount(0); // Remove unsupported size selection.
  customer.once("dialog", (dialog) => dialog.accept()); // Accept the existing added-to-cart notice.
  await customer.getByRole("button", { name: /ADD TO CART/i }).click(); await customer.goto("/cart"); // Keep only a public cart draft.
  await customer.getByRole("button", { name: /My Addresses/ }).first().click(); // Open the actual saved-address flow.
  await customer.getByRole("button", { name: "+ ADD NEW ADDRESS", exact: true }).click(); // Create one owned address.
  await customer.getByPlaceholder("Nguyen Van A").fill("Browser Customer"); await customer.getByPlaceholder("0901234567").fill("0901234567"); // Set receiver details.
  await customer.getByPlaceholder("Ho Chi Minh City").fill("Test province"); await customer.getByPlaceholder("Saigon Ward").fill("Test ward"); // Use the manual directory fallback.
  await customer.getByPlaceholder("House number, street name...").fill("Test street"); // Preserve one shipping snapshot.
  await customer.getByPlaceholder("District (optional)").fill("Test district"); // Exercise nullable district persistence through the real form.
  await customer.getByRole("button", { name: "SAVE ADDRESS", exact: true }).click(); // Persist the address through PostgreSQL.
  await expect(customer.getByPlaceholder("Nguyen Van A")).toHaveCount(0); // Close the editor only after success.
  await customer.getByRole("button", { name: /Close address/i }).click(); // Return to the cart.
  await customer.getByRole("button", { name: "CHECK OUT", exact: true }).click(); // Open wallet checkout.
  const checkout = customer.getByRole("dialog", { name: "Checkout", exact: true }); // Scope shipping and payment controls.
  await checkout.locator('input[type="radio"]').first().check(); // Choose the saved address explicitly.
  await checkout.getByRole("button", { name: "CONTINUE TO PAYMENT", exact: true }).click(); // Create a pending order before spending funds.
  await expect(checkout.getByText("Confirmed total: 130.000 VND")).toBeVisible(); // Use the backend-confirmed total.
  await checkout.getByRole("button", { name: "PAY FROM WALLET", exact: true }).click(); await expect(customer).toHaveURL(/\/orders$/); // Debit the wallet once.
  await walletBalance(customer, "9.870.000 VND"); // Verify exact subtraction.
  await customer.reload(); await expect(customer.getByText(`Cotton Tee Browser ${suffix}`, { exact: true })).toBeVisible(); // Restore authentication and persisted orders after refresh.
  await customer.getByRole("button", { name: "View details", exact: true }).click(); await expect(customer.getByRole("dialog", { name: "Record details" })).toContainText("130.000 VND"); await expect(customer.getByRole("dialog", { name: "Record details" })).toContainText("Test district"); await customer.getByRole("button", { name: "Close", exact: true }).click(); // Exercise the order detail endpoint and complete address snapshot.
  await seller.reload(); await seller.getByRole("button", { name: "Mark Shipped", exact: true }).click(); await expect(seller.getByRole("button", { name: "Mark Delivered", exact: true })).toBeVisible(); // Fulfill strictly in sequence.
  await seller.getByRole("button", { name: "Mark Delivered", exact: true }).click(); await expect(seller.getByRole("button", { name: "Mark Delivered", exact: true })).toHaveCount(0); // Record delivery on the backend.
  await customer.reload(); await customer.getByRole("button", { name: "Make a Complaint", exact: true }).click(); // Open the delivered order's complaint flow.
  await customer.getByPlaceholder("Describe the issue with your order...").fill("Damaged browser test item"); // Keep the refund amount server-managed.
  await customer.getByRole("button", { name: "SUBMIT REQUEST", exact: true }).click(); await expect(customer.getByPlaceholder("Describe the issue with your order...")).toHaveCount(0); // Commit the complaint and order history together.
  await customer.getByRole("button", { name: "View details", exact: true }).click(); await expect(customer.getByRole("dialog", { name: "Record details" })).toContainText("Damaged browser test item"); await customer.getByRole("button", { name: "Close", exact: true }).click(); // Exercise the complaint detail endpoint.
  await seller.reload(); await seller.getByRole("button", { name: /^Complaints \(/ }).click(); await seller.getByRole("button", { name: "Approve", exact: true }).click(); // Approve through the canonical seller endpoint.
  await seller.getByRole("button", { name: /^Refund Transactions \(/ }).click(); await expect(seller.getByText(/Refund Tx #/)).toBeVisible(); // Display an actual refund_transaction record.
  await customer.reload(); await walletBalance(customer, "10.000.000 VND"); // Verify the full wallet round trip.
  await customer.goto(`/products?q=${encodeURIComponent(`Cotton Tee Browser ${suffix}`)}`); await customer.getByRole("button", { name: `View Cotton Tee Browser ${suffix}`, exact: true }).click(); // Start an independent paid-cancellation example.
  customer.once("dialog", (dialog) => dialog.accept()); await customer.getByRole("button", { name: /ADD TO CART/i }).click(); await customer.goto("/cart"); // Reuse the persisted saved address.
  await customer.getByRole("button", { name: "CHECK OUT", exact: true }).click(); await customer.getByRole("dialog", { name: "Checkout" }).locator('input[type="radio"]').first().check(); // Select the owned address.
  await customer.getByRole("button", { name: "CONTINUE TO PAYMENT", exact: true }).click(); await customer.getByRole("button", { name: "PAY FROM WALLET", exact: true }).click(); // Pay once from the wallet.
  await expect(customer).toHaveURL(/\/orders$/); // Wait for checkout navigation before opening the account menu.
  await walletBalance(customer, "9.870.000 VND"); customer.once("dialog", (dialog) => dialog.accept()); await customer.getByRole("button", { name: "Cancel Order", exact: true }).click(); // Return the paid amount and stock together.
  await walletBalance(customer, "10.000.000 VND"); await expect(customer.getByRole("button", { name: "Cancel Order", exact: true })).toHaveCount(0); // Do not allow a second credit.
  await seller.getByRole("button", { name: /^My Store Items \(/ }).click(); await seller.getByRole("button", { name: "+ ADD NEW ITEM", exact: true }).click(); await seller.getByPlaceholder("Cotton Tee S14-1").fill(`Cotton Tee Expensive ${suffix}`); // Create an unaffordable real item.
  await seller.locator('form input[type="number"]').nth(0).fill("10000001"); await seller.locator('form input[type="number"]').nth(1).fill("1"); await seller.getByRole("button", { name: "ADD ITEM", exact: true }).click(); // Price exceeds the starting wallet.
  await expect(seller.getByPlaceholder("Cotton Tee S14-1")).toHaveCount(0); await customer.goto(`/products?q=${encodeURIComponent(`Cotton Tee Expensive ${suffix}`)}`); await customer.getByRole("button", { name: `View Cotton Tee Expensive ${suffix}`, exact: true }).click(); // Load live item details.
  customer.once("dialog", (dialog) => dialog.accept()); await customer.getByRole("button", { name: /ADD TO CART/i }).click(); await customer.goto("/cart"); // Preserve a new public draft only.
  await customer.getByRole("button", { name: "CHECK OUT", exact: true }).click(); await customer.getByRole("dialog", { name: "Checkout" }).locator('input[type="radio"]').first().check(); await customer.getByRole("button", { name: "CONTINUE TO PAYMENT", exact: true }).click(); // Reserve a pending order without spending money.
  await customer.getByRole("button", { name: "PAY FROM WALLET", exact: true }).click(); await expect(customer.getByRole("dialog", { name: "Checkout" }).getByRole("alert")).toContainText("wallet balance is insufficient"); // Keep failed payment recoverable.
  await customer.getByRole("button", { name: "View pending order", exact: true }).click(); customer.once("dialog", (dialog) => dialog.accept()); await customer.getByRole("button", { name: "Cancel Order", exact: true }).click(); // Cancel the unpaid reservation.
  await walletBalance(customer, "10.000.000 VND"); // Never credit an unpaid order.
  expect(errors).toEqual([]); // Require no browser runtime exceptions.
  await customerContext.close(); await sellerContext.close(); // Discard credentials without canceling accepted backend work.
}); // End full real-backend browser flow.

test("failed login keeps values and logout prevents private account restoration", async ({ page }): Promise<void> => { // Verify a common failure and account cleanup.
  const suffix = `isolation-${Date.now()}`; await register(page, "customer", suffix); // Create an independent customer through the UI.
  await page.goto("/orders"); await expect(page.getByText("You haven't placed any orders yet.")).toBeVisible(); // Exclude another account's persisted orders.
  await openAccount(page); await page.getByRole("button", { name: "Log Out", exact: true }).click(); // Discard the access token.
  await page.goto("/orders"); await expect(page.getByText("Log in as a customer to view orders.")).toBeVisible(); // Do not restore a local mock profile.
  await openAccount(page); await page.getByRole("button", { name: "Log in / Register", exact: true }).click(); // Reopen login.
  const dialog = page.getByRole("dialog", { name: "Account", exact: true }); // Keep login fields scoped.
  await dialog.getByPlaceholder("customer@commondays.vn").fill(`customer-${suffix}@example.com`); await dialog.getByPlaceholder("Enter your password").fill("WrongPassword42!"); // Submit invalid credentials.
  await dialog.getByRole("button", { name: "LOG IN", exact: true }).click(); await expect(dialog.getByRole("alert")).toContainText("Invalid email or password."); // Show the backend error in the open form.
  await expect(dialog.getByPlaceholder("customer@commondays.vn")).toHaveValue(`customer-${suffix}@example.com`); // Preserve the entered email.
}); // End login/logout isolation.

test("dark storefront and checkout keep the shared theme and readable surfaces", async ({ page }): Promise<void> => { // Recheck existing pages and dialogs after site-wide color changes.
  await register(page, "customer", `dark-${Date.now()}`); // Use another real disposable account.
  await page.getByRole("button", { name: "Switch to dark theme", exact: true }).click(); // Apply the global saved preference.
  await walletBalance(page, "10.000.000 VND"); await page.goto("/products"); // Reuse real public catalog items created by the preceding scenario.
  await page.getByRole("button", { name: /^View / }).first().click(); // Open fresh backend-backed item details through its accessible role.
  page.once("dialog", (dialog) => dialog.accept()); await page.getByRole("button", { name: /ADD TO CART/i }).click(); // Keep only the public cart draft locally.
  await page.goto("/cart"); await page.getByRole("button", { name: "CHECK OUT", exact: true }).click(); // Inspect the existing checkout dialog before any order write.
  await expect(page.getByRole("dialog", { name: "Checkout", exact: true })).toBeVisible(); await expect(page.locator("html")).toHaveAttribute("data-theme", "dark"); // Preserve the theme across routes and overlays.
  await page.screenshot({ path: "agent_workspace/artifacts/commerce-dark-checkout.png", fullPage: true }); // Inspect contrast without network traces.
  await page.goto("/"); await page.setViewportSize({ width: 390, height: 844 }); // Inspect original banners and assets in the mobile theme.
  await expect.poll(() => page.evaluate((): boolean => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true); // Keep the original storefront responsive.
  await page.screenshot({ path: "agent_workspace/artifacts/commerce-mobile-dark.png", fullPage: true }); // Preserve product/banner colors in dark mode.
}); // End the dark commerce regression scenario.
