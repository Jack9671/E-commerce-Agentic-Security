import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"; // Exercise real complaint screens and scoped type controls.
import { afterEach, expect, test, vi } from "vitest"; // Isolate component state and service substitutes.
import { MemoryRouter } from "react-router-dom"; // Retain real route/query behavior.
import { ComplaintsPage } from "../../../src/pages/Complaints"; // Test the production selector and form.
import { OrdersPage } from "../../../src/pages/OrdersPage"; // Verify every order can reach a complaint form.
import { SellerPage } from "../../../src/pages/SellerPage"; // Test review controls after final statuses.
import { useStore } from "../../../src/context/StoreContext"; // Replace only the account/service boundary.
import type { Account, ComplaintRecord, OrderRecord, OrderStatus } from "../../../src/types"; // Keep synthetic records aligned with the actual contract.

vi.mock("../../../src/context/StoreContext", (): object => ({ useStore: vi.fn() })); // Never call an external backend in component tests.
afterEach((): void => cleanup()); // Release each rendered screen.
const account: Account = { account_id: 18, customer_id: 18, role: "customer", name: "Test Customer", email: "customer@example.com", wallet_balance_vnd: "10000000.00", seller_id: null, store_id: null, store_name: null }; // Use one minimal customer example.
function order(id: number, status: OrderStatus): OrderRecord { // Build conventional typed order fixtures.
  return { order_id: id, customer_id: 18, store_id: 5, store_name: "Test store", receiver_name: "Test Customer", receiver_phone: "0901234567", delivery_address: "Test street", status, shipping_fee_vnd: "30000.00", total_amount_vnd: "130000.00", created_at: "2026-12-01T00:00:00", delivered_at: null, items: [] }; // Supply the complete public record.
} // End fixture builder.
function complaint(id: number, orderId: number, type: ComplaintRecord["type"], status: ComplaintRecord["status"]): ComplaintRecord { // Build real complaint response shapes.
  return { complaint_id: id, order_id: orderId, customer_id: 18, type, status, description: "Test complaint", created_at: "2026-12-01T00:00:00", amount_vnd: type === "refund" ? "130000.00" : null, new_delivery_address: null, refund_transaction: null }; // Keep non-refund records nonfinancial.
} // End complaint fixture builder.
function store(orders: OrderRecord[], complaints: ComplaintRecord[] = []): ReturnType<typeof useStore> { // Share only screen dependencies.
  return { account, orders, complaints, products: [], refunds: [], submitComplaint: vi.fn().mockResolvedValue({}), reviewComplaint: vi.fn().mockResolvedValue({}), openAuthModal: vi.fn(), cancelOrder: vi.fn(), payOrder: vi.fn() } as unknown as ReturnType<typeof useStore>; // Production context remains unchanged.
} // End context fixture builder.

test("type switching keeps controls available and replaces stale refund selections", async (): Promise<void> => { // Do not trap users in an empty refund form.
  const context = store([order(123, "pending")]); // A pending order supports only a non-refund complaint.
  vi.mocked(useStore).mockReturnValue(context); // Install one authenticated account.
  render(<MemoryRouter><ComplaintsPage /></MemoryRouter>); // Render real validation and async submission behavior.
  fireEvent.click(screen.getByRole("button", { name: "+ SUBMIT COMPLAINT / REFUND" })); // Open the default refund form.
  expect((screen.getByRole("button", { name: "SUBMIT REQUEST" }) as HTMLButtonElement).disabled).toBe(true); // Prevent empty refund submissions.
  fireEvent.click(within(screen.getByRole("form", { name: "Submit complaint" })).getByRole("button", { name: "Delivery", exact: true })); // Keep this control visible despite no eligible refund order.
  await waitFor(() => expect((screen.getByLabelText("Select Order *") as HTMLSelectElement).value).toBe("123")); // Select the pending owned order.
  fireEvent.click(within(screen.getByRole("form", { name: "Submit complaint" })).getByRole("button", { name: "Refund", exact: true })); // Remove an order that fails refund eligibility.
  await waitFor(() => expect((screen.getByLabelText("Select Order *") as HTMLSelectElement).value).toBe("")); // Never retain the stale pending order.
  fireEvent.click(within(screen.getByRole("form", { name: "Submit complaint" })).getByRole("button", { name: "Others", exact: true })); // Other complaints also accept any status.
  fireEvent.change(screen.getByPlaceholderText("Describe the issue with your order..."), { target: { value: "Test issue" } }); // Keep required input validation.
  await waitFor(() => expect((screen.getByLabelText("Select Order *") as HTMLSelectElement).value).toBe("123")); // Wait for selection revalidation.
  fireEvent.click(screen.getByRole("button", { name: "SUBMIT REQUEST" })); // Submit once through the real hook.
  await waitFor(() => expect(context.submitComplaint).toHaveBeenCalledWith({ order_id: 123, type: "others", description: "Test issue", new_delivery_address: null })); // Send no ownership or amount fields.
}); // End empty-selector recovery.

test("refund options include both statuses and exclude only active refund complaints", (): void => { // Align browser hints with POL-RF-001.
  vi.mocked(useStore).mockReturnValue(store([order(1, "delivered"), order(2, "delivered_complaint"), order(3, "delivered_complaint"), order(4, "delivered"), order(5, "shipped")], [complaint(1, 2, "refund", "rejected"), complaint(2, 3, "refund", "pending"), complaint(3, 4, "refund", "approved")])); // Keep a rejected refund eligible.
  render(<MemoryRouter><ComplaintsPage /></MemoryRouter>); // Use actual memoized selection logic.
  fireEvent.click(screen.getByRole("button", { name: "+ SUBMIT COMPLAINT / REFUND" })); // Inspect default refund eligibility.
  expect(Array.from((screen.getByLabelText("Select Order *") as HTMLSelectElement).options, (option: HTMLOptionElement): string => option.value)).toEqual(["1", "2"]); // Exclude shipped and active-refund orders.
  fireEvent.click(within(screen.getByRole("form", { name: "Submit complaint" })).getByRole("button", { name: "Delivery", exact: true })); // Switch to the unrestricted business flow.
  expect((screen.getByLabelText("Select Order *") as HTMLSelectElement).options.length).toBe(5); // Every owned order is selectable.
}); // End order eligibility hints.

test("every order status exposes complaint navigation", (): void => { // Include pending and canceled orders.
  const statuses: OrderStatus[] = ["pending", "paid", "shipped", "delivered", "delivered_complaint", "canceled"]; // Cover the complete order enum.
  vi.mocked(useStore).mockReturnValue(store(statuses.map((status: OrderStatus, index: number): OrderRecord => order(index + 1, status)))); // Use independent synthetic records.
  render(<MemoryRouter><OrdersPage /></MemoryRouter>); // Keep actual navigation buttons.
  expect(screen.getAllByRole("button", { name: "Make a Complaint", exact: true })).toHaveLength(6); // Do not gate complaint navigation on delivery.
}); // End order navigation coverage.

test("seller can review finalized non-refunds while finalized refunds have no review controls", (): void => { // Keep pending-only behavior exclusive to refunds.
  const context = store([order(123, "delivered_complaint")], [complaint(1, 123, "delivery", "approved"), complaint(2, 123, "others", "rejected"), complaint(3, 123, "refund", "approved")]); // Provide all final-status examples together.
  context.account = { ...account, account_id: 205, role: "seller", customer_id: null, wallet_balance_vnd: null, seller_id: 205, store_id: 5, store_name: "Test store" }; // Bind the actual owning seller store.
  vi.mocked(useStore).mockReturnValue(context); // Keep normal seller filters and rendering.
  render(<MemoryRouter><SellerPage /></MemoryRouter>); // Render the production review portal.
  fireEvent.click(screen.getByRole("button", { name: "Complaints (3)" })); // Show the complaint list.
  expect(screen.getAllByRole("button", { name: "Approve", exact: true })).toHaveLength(2); // Only the two non-refunds remain revisable.
  expect(screen.getAllByRole("button", { name: "Reject", exact: true })).toHaveLength(2); // Preserve the same type-aware condition for rejection.
}); // End seller review visibility.
