import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useStore } from "../context/StoreContext";
import { useAction } from "../hooks/useAction"; // Serialize financial actions.
import { ActionNotice } from "../components/ActionNotice"; // Display backend failures.
import { DetailsModal } from "../components/DetailsModal"; // Use real detail reads.
import { orderApi } from "../lib/api"; // Load current order details.
import { formatMoney } from "../lib/money"; // Preserve decimal-string amounts.
import type { OrderStatus, OrderRecord } from "../types";

type OrderTab = "all" | OrderStatus;

const ORDER_TABS: { key: OrderTab; label: string }[] = [
  { key: "all", label: "All" },
  { key: "pending", label: "Pending" },
  { key: "paid", label: "Paid" },
  { key: "shipped", label: "Shipped" },
  { key: "delivered", label: "Delivered" },
  { key: "delivered_complaint", label: "Complaint" },
  { key: "canceled", label: "Canceled" },
];

const STATUS_LABELS: Record<OrderStatus, string> = {
  pending: "Pending",
  paid: "Paid",
  shipped: "Shipped",
  delivered: "Delivered",
  delivered_complaint: "Delivered (Complaint)",
  canceled: "Canceled",
};

function getStatusBadgeClass(status: OrderStatus): string {
  switch (status) {
    case "canceled":
      return "bg-[#FEE2E2] text-[var(--accent)]";
    case "delivered":
      return "bg-[#DCFCE7] text-[#166534]";
    case "delivered_complaint":
      return "bg-[#FEF3C7] text-[#92400E]";
    case "shipped":
      return "bg-[#DBEAFE] text-[#1E40AF]";
    case "paid":
      return "bg-[#E0E7FF] text-[#3730A3]";
    case "pending":
    default:
      return "bg-[var(--surface-muted)] text-[var(--brand-ink)]";
  }
}

function parseTimestamp(dateStr: string | null): number {
  if (!dateStr) return 0;
  const isoTime = Date.parse(dateStr);
  if (!Number.isNaN(isoTime)) return isoTime;

  const parts = dateStr.split("/");
  if (parts.length === 3) {
    const [day, month, year] = parts.map(Number);
    return new Date(year, month - 1, day).getTime();
  }
  return 0;
}

function formatDateTime(dateStr: string | null): string {
  if (!dateStr) return "";
  const time = Date.parse(dateStr);
  if (Number.isNaN(time)) return dateStr;
  return new Date(time).toLocaleString("vi-VN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function OrdersPage() {
  const { account, orders, cancelOrder, payOrder, openAuthModal } = useStore(); // Use only customer-owned backend records.
  const action = useAction(); // Prevent duplicate payment and cancellation clicks.
  const [details, setDetails] = useState<OrderRecord | null>(null); // Open verified detail responses only.
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<OrderTab>("all");

  const processedOrders = useMemo(() => {
    const filtered =
      activeTab === "all"
        ? [...orders]
        : orders.filter(
            (order) => order.status?.toLowerCase() === activeTab
          );

    return filtered.sort((a, b) => {
      const diff =
        parseTimestamp(b.created_at) - parseTimestamp(a.created_at);
      if (diff !== 0) return diff;
      return (b.order_id ?? 0) - (a.order_id ?? 0);
    });
  }, [orders, activeTab]);

  const tabCounts = useMemo(() => {
    const counts: Record<OrderTab, number> = {
      all: orders.length,
      pending: 0,
      paid: 0,
      shipped: 0,
      delivered: 0,
      delivered_complaint: 0,
      canceled: 0,
    };

    for (const order of orders) {
      const st = order.status?.toLowerCase() as OrderTab;
      if (st in counts && st !== "all") {
        counts[st] += 1;
      }
    }
    return counts;
  }, [orders]);

  const handleCancel = (orderId: number, status: OrderStatus) => {
    const normalized = status?.toLowerCase();
    if (normalized !== "pending" && normalized !== "paid") {
      return;
    }
    if (!window.confirm("Are you sure you want to cancel this order?")) return;
    void action.run(() => cancelOrder(orderId)); // Update only after the transaction succeeds.
  };

  if (account?.role !== "customer") return <main className="p-12 text-center"><p>Log in as a customer to view orders.</p><button type="button" onClick={(): void => openAuthModal()} className="mt-4 font-bold text-[var(--accent)]">LOG IN / REGISTER</button></main>; // Protect the customer page as well as its API.

  return (
    <main className="bg-[var(--surface)] px-6 md:px-16 pt-12 pb-24 min-h-[75vh]">
      <ActionNotice busy={action.busy} error={action.error} />
      <DetailsModal record={details} onClose={() => setDetails(null)} />
      <h1 className="text-[var(--accent)] text-[38px] font-extrabold mb-4">
        Order Details
      </h1>
      <hr className="border-t border-[var(--border-strong)] mb-6" />

      {/* ORDER STATUS TABS */}
      <div
        role="tablist"
        aria-label="Order status tabs"
        className="flex flex-wrap gap-2.5 mb-8"
      >
        {ORDER_TABS.map((tab) => {
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveTab(tab.key)}
              className={`px-5 py-2 rounded-full text-sm font-extrabold transition cursor-pointer ${
                isActive
                  ? "bg-[var(--accent-button)] text-white shadow-sm"
                  : "bg-[var(--surface-muted)] text-[var(--brand-ink)] hover:bg-[var(--surface-muted)]"
              }`}
            >
              {tab.label} ({tabCounts[tab.key]})
            </button>
          );
        })}
      </div>

      {orders.length === 0 ? (
        <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
          <p>You haven&apos;t placed any orders yet.</p>
          <Link
            to="/products"
            className="inline-block mt-4 bg-[var(--border-strong)] text-white rounded-full py-3.5 px-8 text-[17px] font-extrabold tracking-[0.5px] transition duration-200 hover:bg-[var(--accent-button)] hover:-translate-y-0.5"
          >
            SHOP NOW
          </Link>
        </div>
      ) : processedOrders.length === 0 ? (
        <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
          <p>
            No orders found in &ldquo;
            {ORDER_TABS.find((t) => t.key === activeTab)?.label}&rdquo;.
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-6">
          {processedOrders.map((order) => {
            const normalizedStatus = order.status?.toLowerCase() as OrderStatus;
            const canCancel =
              normalizedStatus === "pending" || normalizedStatus === "paid";
            const isDeliveredComplaint =
              normalizedStatus === "delivered_complaint";
            const totalDisplay = formatMoney(order.total_amount_vnd); // Display exact saved money.
            const storeName = order.store_name;

            return (
              <article
                key={order.order_id}
                className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl px-6 sm:px-7 py-6"
              >
                <div className="flex flex-wrap justify-between items-center gap-3 pb-3.5 border-b border-[var(--border)] mb-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-lg font-extrabold text-[var(--accent)]">
                      Order #{order.order_id}
                    </span>
                    <Link
                      to={`/products?store=${order.store_id}`}
                      className="bg-[var(--surface)] border border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)] hover:text-[var(--accent)] rounded-full px-3 py-0.5 text-xs font-extrabold no-underline transition"
                    >
                      {storeName} (Store #{order.store_id})
                    </Link>
                    <span className="text-[13px] text-[var(--muted)]">
                      Customer #{order.customer_id} • Placed on{" "}
                      {formatDateTime(order.created_at)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5">
                    <span
                      className={`text-xs font-extrabold uppercase px-3.5 py-1.5 rounded-full ${getStatusBadgeClass(
                        normalizedStatus
                      )}`}
                    >
                      {STATUS_LABELS[normalizedStatus] ?? order.status}
                    </span>

                    <button type="button" disabled={action.busy} className="rounded-full border border-[var(--border-strong)] px-3 py-1 text-xs font-bold" onClick={() => { void action.run(() => orderApi.detail(order.order_id)).then((result) => { if (result.ok) setDetails(result.value); }); }}>View details</button>
                    {normalizedStatus === "pending" && <button type="button" disabled={action.busy} className="rounded-full bg-[#166534] px-4 py-1 text-xs font-bold text-white" onClick={() => { void action.run(() => payOrder(order.order_id)); }}>Pay from wallet</button>}
                    {canCancel && (
                      <button
                        type="button"
                        disabled={action.busy}
                        onClick={() => handleCancel(order.order_id, order.status)}
                        className="bg-transparent text-[var(--accent)] border-[1.5px] border-[var(--accent)] rounded-full px-3.5 py-1 text-xs font-extrabold cursor-pointer transition hover:bg-[var(--accent-button)] hover:text-white"
                      >
                        Cancel Order
                      </button>
                    )}

                      <button
                        type="button"
                        onClick={() =>
                          navigate(`/complaints?order_id=${order.order_id}`)
                        }
                        className="bg-[var(--info)] text-white border-none rounded-full px-4 py-1.5 text-xs font-extrabold cursor-pointer transition hover:opacity-90"
                      >
                        Make a Complaint
                      </button>

                    {isDeliveredComplaint && (
                      <Link
                        to="/complaints"
                        className="bg-[var(--surface-muted)] text-[var(--brand-ink)] rounded-full px-4 py-1.5 text-xs font-extrabold transition hover:bg-[var(--surface-muted)]"
                      >
                        View Complaint
                      </Link>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                  <div>
                    <h4 className="text-sm font-extrabold text-[var(--info)] uppercase mb-2.5">
                      Items Ordered
                    </h4>
                    {order.items.map((item) => (
                      <p
                        key={item.item_id}
                        className="text-sm leading-relaxed text-[var(--ink)]"
                      >
                        <strong>{item.name}</strong> (Item #{item.item_id}) ×{" "}
                        {item.quantity} —{" "}
                        {formatMoney(item.snapshot_price_vnd)}
                      </p>
                    ))}
                    <p className="text-[var(--accent)] font-extrabold text-base mt-2">
                      Total Amount: {totalDisplay}
                    </p>
                    {order.delivered_at && (
                      <p className="text-xs text-[#166534] font-bold mt-1">
                        Delivered on {formatDateTime(order.delivered_at)}
                      </p>
                    )}
                  </div>

                  <div>
                    <h4 className="text-sm font-extrabold text-[var(--info)] uppercase mb-2.5">
                      Receiver &amp; Shipping Info
                    </h4>
                    <p className="text-sm leading-relaxed text-[var(--ink)]">
                      <strong>{order.receiver_name}</strong> (
                      {order.receiver_phone})
                    </p>
                    <p className="text-sm leading-relaxed text-[var(--ink)]">
                      Delivery Address: {order.delivery_address}
                    </p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}
