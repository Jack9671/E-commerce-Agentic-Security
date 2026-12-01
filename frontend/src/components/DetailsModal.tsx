import type { ReactNode } from "react"; // Render detail reads within existing pages.
import type { ComplaintRecord, OrderRecord } from "../types"; // Match the backend's detail contracts.
import { formatMoney } from "../lib/money"; // Preserve exact monetary display.

export function DetailsModal({ record, onClose }: { record: OrderRecord | ComplaintRecord | null; onClose: () => void }): ReactNode { // Share the small details dialog.
  if (!record) return null; // Render only after a successful detail request.
  const order = "items" in record ? record : null; // Distinguish order details without a second local model.
  const complaint = "description" in record ? record : null; // Preserve complaint subtype details.
  return <div className="fixed inset-0 z-[2200] flex items-center justify-center bg-black/55 p-5" onClick={(event): void => { if (event.target === event.currentTarget) onClose(); }}>
    <section role="dialog" aria-modal="true" aria-label="Record details" className="w-full max-w-xl rounded-2xl bg-[var(--canvas)] p-7 shadow-xl">
      <button type="button" onClick={onClose} className="float-right font-bold text-[var(--accent)]">Close</button>
      <h2 className="mb-4 text-xl font-extrabold text-[var(--accent)]">{order ? `Order #${order.order_id}` : `Complaint #${complaint?.complaint_id}`}</h2>
      <p className="mb-3 font-bold">Status: {record.status}</p>
      {order && <><p>{order.store_name}</p><p>{order.receiver_name} · {order.receiver_phone}</p><p>{order.delivery_address}</p><ul className="my-4 space-y-2">{order.items.map((line) => <li key={line.item_id}>{line.name} × {line.quantity} — {formatMoney(line.snapshot_price_vnd)}</li>)}</ul><p className="font-bold">Total: {formatMoney(order.total_amount_vnd)}</p></>}
      {complaint && <><p>Order #{complaint.order_id} · {complaint.type}</p><p className="my-3 whitespace-pre-wrap">{complaint.description}</p>{complaint.new_delivery_address && <p>Requested delivery address: {complaint.new_delivery_address}</p>}{complaint.amount_vnd && <p>Refund amount: {formatMoney(complaint.amount_vnd)}</p>}{complaint.refund_transaction && <p>Recorded refund #{complaint.refund_transaction.refund_transaction_id}</p>}</>}
    </section>
  </div>; // Keep implementation data and raw JSON out of the user flow.
} // End detail dialog.
