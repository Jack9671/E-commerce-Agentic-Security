import type { Money } from "../lib/money"; // Preserve decimal strings throughout application state.

export type AccountRole = "customer" | "seller"; // Match the database role enum.
export type Gender = "women" | "men"; // Describe derived catalog filters.
export type Category = "tee" | "shirt" | "polo" | "skirt" | "short" | "tote"; // Match the contract's prefix mapping.
export type PriceRange = "all" | "under250" | "250to350" | "over350"; // Keep existing storefront controls.
export type OrderStatus = "pending" | "paid" | "shipped" | "delivered" | "delivered_complaint" | "canceled"; // Match PostgreSQL lifecycle values.
export type AddressLabel = "Home" | "Work" | "Other"; // Match the address constraint.
export type ComplaintType = "refund" | "delivery" | "others"; // Match subtype tables.
export type ProcessStatus = "pending" | "approved" | "rejected" | "error"; // Exclude obsolete statuses.

export interface Account { // Treat /auth/me as the account authority.
  account_id: number; // Let PostgreSQL allocate identities.
  role: AccountRole; // Use the verified database role.
  name: string; // Display the public profile name.
  email: string; // Display normalized email.
  customer_id: number | null; // Populate only for customers.
  wallet_balance_vnd: Money | null; // Preserve unavailable legacy balances as null.
  seller_id: number | null; // Populate only for sellers.
  store_id: number | null; // Resolve through the database seller relationship.
  store_name: string | null; // Never derive names from store identifiers.
} // End public profile.
export interface SavedAddress { // Match public.customer_address.
  address_id: number; // Identify the saved address.
  customer_id: number; // Identify its owning customer.
  label: AddressLabel; // Preserve the stored label.
  is_default: boolean; // Enforce at most one on the backend.
  receiver_name: string; // Store the receiver name.
  phone: string; // Store ten ASCII digits.
  province_name: string; // Store the selected province.
  district_name: string | null; // Preserve the optional district.
  ward_name: string; // Store the selected ward.
  street: string; // Store the street text.
  updated_at: string; // Return the database timestamp.
} // End saved address.
export type AddressFormPayload = Omit<SavedAddress, "address_id" | "customer_id" | "updated_at">; // Reject identity fields in submissions.
export interface StoreRecord { store_id: number; name: string; address: string | null; item_count: number; } // Match the public directory.
export interface ItemRecord { // Match server item responses.
  item_id: number; // Identify the item.
  store_id: number; // Identify its owning store.
  store_name?: string; // Populate on public catalog responses.
  name: string; // Preserve the canonical stored name.
  gender: Gender | null; // Derive from the name prefix on the backend.
  cat: Category | null; // Keep unknown categories explicit.
  current_price_vnd: Money; // Preserve exact price strings.
  stock_quantity: number; // Use live stock rather than a mock default.
  image_url: string | null; // Preserve the actual stored URL.
} // End wire item.
export interface Product extends ItemRecord { img: string; } // Add a display-only image fallback.
export type ItemFormPayload = { name: string; current_price_vnd: Money; stock_quantity: number; image_url: string | null }; // Send writable columns only.
export interface CartItem { // Keep a public catalog draft in the browser.
  item_id: number; // Refresh this identifier against the backend on restoration.
  store_id: number; // Display its store.
  store_name: string; // Preserve the actual catalog store name.
  name: string; // Display the selected item.
  quantity: number; // Recheck stock at order creation.
  unit_price_vnd: Money; // Show a preview rather than sending a trusted price.
  img: string; // Show its current image or fallback.
} // End cart draft.
export interface OrderItem { item_id: number; name: string; quantity: number; snapshot_price_vnd: Money; image_url: string | null; } // Match saved line items.
export interface OrderRecord { // Match customer and seller order responses.
  order_id: number; // Identify the persisted order.
  customer_id: number; // Identify the customer owner.
  store_id: number; // Identify its one store.
  store_name: string; // Display its database name.
  receiver_name: string; // Preserve the receiver snapshot.
  receiver_phone: string; // Preserve the phone snapshot.
  delivery_address: string; // Preserve the address snapshot.
  status: OrderStatus; // Use backend-authorized transitions.
  shipping_fee_vnd: Money; // Display the fixed shipping fee.
  total_amount_vnd: Money; // Pay this stored amount only.
  created_at: string; // Preserve server creation time.
  delivered_at: string | null; // Set only by seller delivery.
  items: OrderItem[]; // Display saved prices and quantities.
} // End order record.
export type OrderRequest = Pick<OrderRecord, "receiver_name" | "receiver_phone" | "delivery_address"> & { items: { item_id: number; quantity: number }[] }; // Send no prices or actor identifiers.
export interface RefundTransaction { refund_transaction_id: number; complaint_refund_id: number; order_id: number; amount_vnd: Money; } // Represent actual recorded wallet credits.
export interface ComplaintRecord { // Match enriched complaint and refund lists.
  complaint_id: number; // Identify the persisted request.
  customer_id: number; // Identify its submitter.
  order_id: number; // Link its order.
  description: string; // Preserve submitted text.
  type: ComplaintType; // Select the subtype.
  status: ProcessStatus; // Use the exact database enum.
  created_at: string; // Preserve server creation time.
  amount_vnd: Money | null; // Populate only for refunds.
  new_delivery_address: string | null; // Preserve optional delivery complaint details.
  refund_transaction: RefundTransaction | null; // Populate only after recorded approval.
} // End complaint record.
export type ComplaintRequest = Pick<ComplaintRecord, "order_id" | "type" | "description" | "new_delivery_address">; // Keep identity and amounts server-owned.
