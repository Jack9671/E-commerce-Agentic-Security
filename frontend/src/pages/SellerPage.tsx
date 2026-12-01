import { useMemo, useState, type FormEvent } from "react";
import { useAction } from "../hooks/useAction"; // Serialize seller writes.
import { ActionNotice } from "../components/ActionNotice"; // Keep failed item editors open.
import { compareMoney, formatMoney } from "../lib/money"; // Sort and display exact money.
import { imageFor } from "../lib/images"; // Preserve stored URLs and use display-only fallbacks.
import { useStore } from "../context/StoreContext";
import type {
  ComplaintType,
  OrderStatus,
  ProcessStatus,
  Product,
} from "../types";

type SellerTab = "orders" | "complaints" | "refunds" | "items";

const ORDER_STATUS_OPTIONS: ("all" | OrderStatus)[] = [
  "all",
  "pending",
  "paid",
  "shipped",
  "delivered",
  "delivered_complaint",
  "canceled",
];

const COMPLAINT_TYPE_OPTIONS: ("all" | ComplaintType)[] = [
  "all",
  "refund",
  "delivery",
  "others",
];

const PROCESS_STATUS_OPTIONS: ("all" | ProcessStatus)[] = [
  "all",
  "pending",
  "approved",
  "rejected",
  "error",
];

function getProcessBadgeClass(status: ProcessStatus): string {
  switch (status) {
    case "approved":
      return "bg-[#DCFCE7] text-[#166534]";
    case "rejected":
    case "error":
      return "bg-[#FEE2E2] text-[var(--accent)]";
    case "pending":
    default:
      return "bg-[#FEF3C7] text-[#92400E]";
  }
}

export function SellerPage() {
  const {
    account,
    openAuthModal,
    products,
    createItem,
    updateItem,
    deleteItem,
    orders,
    updateOrderStatus,
    complaints,
    refunds,
    reviewComplaint,
  } = useStore();

  const action = useAction(); // Prevent repeated review and inventory writes.
  const [itemImageUrl, setItemImageUrl] = useState(""); // Preserve the actual stored image URL.
  const [activeTab, setActiveTab] = useState<SellerTab>("orders");

  // Order filters & sorting
  const [orderStatusFilter, setOrderStatusFilter] = useState<
    "all" | OrderStatus
  >("all");
  const [orderSearch, setOrderSearch] = useState("");
  const [orderSortBy, setOrderSortBy] = useState<
    "created_desc" | "created_asc" | "amount_desc" | "amount_asc" | "id_desc"
  >("created_desc");

  // Complaint filters & sorting
  const [complaintTypeFilter, setComplaintTypeFilter] = useState<
    "all" | ComplaintType
  >("all");
  const [complaintStatusFilter, setComplaintStatusFilter] = useState<
    "all" | ProcessStatus
  >("all");
  const [complaintSortBy, setComplaintSortBy] = useState<
    "created_desc" | "created_asc" | "id_desc" | "order_desc"
  >("created_desc");

  // Refund transaction filters & sorting
  const [refundStatusFilter, setRefundStatusFilter] = useState<
    "all" | ProcessStatus
  >("all");
  const [refundSortBy, setRefundSortBy] = useState<
    "created_desc" | "amount_desc" | "amount_asc"
  >("created_desc");

  // Item CRUD modal state
  const [itemSearch, setItemSearch] = useState("");
  const [isItemModalOpen, setIsItemModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<Product | null>(null);
  const [itemName, setItemName] = useState("");
  const [itemPrice, setItemPrice] = useState("250000");
  const [itemStock, setItemStock] = useState("20");

  const isSeller = account?.role === "seller" && Boolean(account.store_id);
  const storeId = account?.store_id ?? "0.00";

  // Store-scoped datasets (strictly filtered by seller's store_id)
  const storeOrders = useMemo(
    () => orders.filter((o) => o.store_id === storeId),
    [orders, storeId]
  );

  const storeOrderIdSet = useMemo(
    () => new Set(storeOrders.map((o) => o.order_id)),
    [storeOrders]
  );

  const storeComplaints = useMemo(
    () => complaints.filter((c) => storeOrderIdSet.has(c.order_id)),
    [complaints, storeOrderIdSet]
  );

  const storeRefunds = useMemo(
    () => refunds, // Use the dedicated backend refund endpoint.
    [refunds]
  );

  const storeItems = useMemo(
    () => products.filter((p) => p.store_id === storeId),
    [products, storeId]
  );

  // Filtered & sorted orders
  const visibleOrders = useMemo(() => {
    const q = orderSearch.trim().toLowerCase();
    return storeOrders
      .filter((o) =>
        orderStatusFilter === "all" ? true : o.status === orderStatusFilter
      )
      .filter((o) => {
        if (!q) return true;
        return (
          String(o.order_id).includes(q) ||
          String(o.customer_id).includes(q) ||
          o.receiver_name.toLowerCase().includes(q) ||
          o.receiver_phone.includes(q)
        );
      })
      .sort((a, b) => {
        if (orderSortBy === "created_asc") {
          return Date.parse(a.created_at) - Date.parse(b.created_at);
        }
        if (orderSortBy === "amount_desc") {
          return compareMoney(b.total_amount_vnd, a.total_amount_vnd);
        }
        if (orderSortBy === "amount_asc") {
          return compareMoney(a.total_amount_vnd, b.total_amount_vnd);
        }
        if (orderSortBy === "id_desc") {
          return b.order_id - a.order_id;
        }
        return Date.parse(b.created_at) - Date.parse(a.created_at);
      });
  }, [storeOrders, orderStatusFilter, orderSearch, orderSortBy]);

  // Filtered & sorted complaints
  const visibleComplaints = useMemo(() => {
    return storeComplaints
      .filter((c) =>
        complaintTypeFilter === "all" ? true : c.type === complaintTypeFilter
      )
      .filter((c) =>
        complaintStatusFilter === "all"
          ? true
          : c.status === complaintStatusFilter
      )
      .sort((a, b) => {
        if (complaintSortBy === "created_asc") {
          return Date.parse(a.created_at) - Date.parse(b.created_at);
        }
        if (complaintSortBy === "id_desc") {
          return b.complaint_id - a.complaint_id;
        }
        if (complaintSortBy === "order_desc") {
          return b.order_id - a.order_id;
        }
        return Date.parse(b.created_at) - Date.parse(a.created_at);
      });
  }, [
    storeComplaints,
    complaintTypeFilter,
    complaintStatusFilter,
    complaintSortBy,
  ]);

  // Filtered & sorted refund complaints / transactions
  const visibleRefunds = useMemo(() => {
    return storeRefunds
      .filter((c) =>
        refundStatusFilter === "all" ? true : c.status === refundStatusFilter
      )
      .sort((a, b) => {
        const amtA = a.refund_transaction?.amount_vnd ?? a.amount_vnd ?? "0.00";
        const amtB = b.refund_transaction?.amount_vnd ?? b.amount_vnd ?? "0.00";
        if (refundSortBy === "amount_desc") return compareMoney(amtB, amtA);
        if (refundSortBy === "amount_asc") return compareMoney(amtA, amtB);
        return Date.parse(b.created_at) - Date.parse(a.created_at);
      });
  }, [storeRefunds, refundStatusFilter, refundSortBy]);

  const visibleItems = useMemo(() => {
    const q = itemSearch.trim().toLowerCase();
    return storeItems.filter(
      (item) =>
        !q ||
        item.name.toLowerCase().includes(q) ||
        String(item.item_id).includes(q)
    );
  }, [storeItems, itemSearch]);

  // Item modal handlers
  const openCreateItemModal = () => {
    setEditingItem(null);
    setItemName("");
    setItemImageUrl(""); action.clear(); // Start with no stored image override.
    setItemPrice("250000");
    setItemStock("20");
    setIsItemModalOpen(true);
  };

  const openEditItemModal = (item: Product) => {
    setEditingItem(item);
    setItemName(item.name);
    setItemImageUrl(item.image_url || ""); action.clear(); // Preserve the original URL rather than its fallback.
    setItemPrice(String(item.current_price_vnd));
    setItemStock(String(item.stock_quantity));
    setIsItemModalOpen(true);
  };

  const handleSaveItem = async (event: FormEvent): Promise<void> => { // Submit writable database columns only.
    event.preventDefault(); // Keep the editor open while the request runs.
    const payload = { name: itemName.trim(), current_price_vnd: itemPrice, stock_quantity: Number(itemStock), image_url: itemImageUrl.trim() || null }; // Do not send derived gender/category values.
    const result = await action.run(async (): Promise<void> => { if (editingItem) await updateItem(editingItem.item_id, payload); else await createItem(payload); }); // Let PostgreSQL allocate new identifiers.
    if (result.ok) setIsItemModalOpen(false); // Preserve values on validation or ownership failure.
  }; // End item submission.

  if (!isSeller) {
    return (
      <main className="bg-[var(--surface)] px-6 md:px-16 pt-12 pb-24 min-h-[75vh]">
      {!isItemModalOpen && <ActionNotice busy={action.busy} error={action.error} />}
        <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold max-w-xl mx-auto">
          <h1 className="text-[var(--accent)] text-2xl font-extrabold mb-3">
            Seller Portal Access Required
          </h1>
          <p className="text-sm mb-6">
            Please log in or register with a <strong>Seller</strong> account to
            manage your store&apos;s orders, complaints, refunds, and inventory.
          </p>
          <button
            type="button" disabled={action.busy}
            onClick={(): void => openAuthModal()}
            className="bg-[var(--accent-button)] text-white border-none rounded-full px-7 py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
          >
            LOG IN / REGISTER AS SELLER
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="bg-[var(--surface)] px-6 md:px-16 pt-12 pb-24 min-h-[75vh]">
      {!isItemModalOpen && <ActionNotice busy={action.busy} error={action.error} />}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div>
          <h1 className="text-[var(--accent)] text-[36px] font-extrabold">
            Seller Dashboard
          </h1>
          <p className="text-sm text-[var(--muted)] font-bold mt-1">
            {account.store_name || `Store #${storeId}`} (Store #{storeId}) •
            Seller #{account.seller_id} ({account.email})
          </p>
        </div>

        <button
          type="button" disabled={action.busy}
          onClick={openCreateItemModal}
          className="bg-[var(--accent-button)] text-white border-none rounded-full px-6 py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
        >
          + ADD NEW ITEM
        </button>
      </div>

      <hr className="border-t border-[var(--border-strong)] mb-6" />

      {/* 4 Main Seller Tabs */}
      <div className="flex flex-wrap gap-2.5 mb-8">
        {(
          [
            { key: "orders", label: `Orders (${storeOrders.length})` },
            {
              key: "complaints",
              label: `Complaints (${storeComplaints.length})`,
            },
            {
              key: "refunds",
              label: `Refund Transactions (${storeRefunds.length})`,
            },
            { key: "items", label: `My Store Items (${storeItems.length})` },
          ] as { key: SellerTab; label: string }[]
        ).map((tab) => (
          <button
            key={tab.key}
            type="button" disabled={action.busy}
            onClick={() => setActiveTab(tab.key)}
            className={`px-5 py-2.5 rounded-full text-sm font-extrabold transition cursor-pointer ${
              activeTab === tab.key
                ? "bg-[var(--accent-button)] text-white shadow-sm"
                : "bg-[var(--surface-muted)] text-[var(--brand-ink)] hover:bg-[var(--surface-muted)]"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ================= TAB 1: ORDERS ================= */}
      {activeTab === "orders" && (
        <section>
          <div className="flex flex-wrap gap-3 mb-6">
            <input
              type="text"
              value={orderSearch}
              onChange={(e) => setOrderSearch(e.target.value)}
              placeholder="Search order ID, customer ID, receiver..."
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-sm outline-none focus:border-[var(--accent)] min-w-[240px]"
            />
            <select
              value={orderStatusFilter}
              onChange={(e) =>
                setOrderStatusFilter(e.target.value as "all" | OrderStatus)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              {ORDER_STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  Status: {st.toUpperCase()}
                </option>
              ))}
            </select>
            <select
              value={orderSortBy}
              onChange={(e) =>
                setOrderSortBy(e.target.value as typeof orderSortBy)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              <option value="created_desc">Sort: Newest First</option>
              <option value="created_asc">Sort: Oldest First</option>
              <option value="amount_desc">Sort: Total High → Low</option>
              <option value="amount_asc">Sort: Total Low → High</option>
              <option value="id_desc">Sort: Order ID Desc</option>
            </select>
          </div>

          {visibleOrders.length === 0 ? (
            <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
              No orders found for Store #{storeId}.
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {visibleOrders.map((order) => (
                <article
                  key={order.order_id}
                  className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-6"
                >
                  <div className="flex flex-wrap justify-between items-center gap-3 pb-3 border-b border-[var(--border)] mb-3">
                    <div>
                      <span className="text-lg font-extrabold text-[var(--accent)]">
                        Order #{order.order_id}
                      </span>
                      <span className="text-xs text-[var(--muted)] ml-3">
                        Customer #{order.customer_id} •{" "}
                        {new Date(order.created_at).toLocaleString("vi-VN")}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-extrabold uppercase px-3 py-1 rounded-full bg-[var(--surface-muted)] text-[var(--brand-ink)]">
                        {order.status}
                      </span>
                      {order.status === "paid" && <button type="button" disabled={action.busy} onClick={() => { void action.run(() => updateOrderStatus(order.order_id, "shipped")); }} className="rounded-full bg-[var(--info)] px-4 py-1 text-xs font-bold text-white">Mark Shipped</button>}
                      {order.status === "shipped" && (
                        <button
                          type="button" disabled={action.busy}
                          onClick={() => { void action.run(() => updateOrderStatus(order.order_id, "delivered")); }}
                          className="bg-[#166534] text-white border-none rounded-full px-3.5 py-1 text-xs font-extrabold cursor-pointer hover:opacity-90"
                        >
                          Mark Delivered
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm text-[var(--ink)]">
                    <div>
                      {order.items.map((it) => (
                        <p key={it.item_id}>
                          <strong>{it.name}</strong> × {it.quantity} —{" "}
                          {formatMoney(it.snapshot_price_vnd)}
                        </p>
                      ))}
                      <p className="font-extrabold text-[var(--accent)] mt-1">
                        Total: {formatMoney(order.total_amount_vnd)}
                      </p>
                    </div>
                    <div>
                      <p>
                        <strong>{order.receiver_name}</strong> (
                        {order.receiver_phone})
                      </p>
                      <p className="text-xs text-[var(--brand-ink)]">
                        {order.delivery_address}
                      </p>
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {/* ================= TAB 2: COMPLAINTS ================= */}
      {activeTab === "complaints" && (
        <section>
          <div className="flex flex-wrap gap-3 mb-6">
            <select
              value={complaintTypeFilter}
              onChange={(e) =>
                setComplaintTypeFilter(e.target.value as "all" | ComplaintType)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              {COMPLAINT_TYPE_OPTIONS.map((t) => (
                <option key={t} value={t}>
                  Type: {t.toUpperCase()}
                </option>
              ))}
            </select>
            <select
              value={complaintStatusFilter}
              onChange={(e) =>
                setComplaintStatusFilter(
                  e.target.value as "all" | ProcessStatus
                )
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              {PROCESS_STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  Status: {st.toUpperCase()}
                </option>
              ))}
            </select>
            <select
              value={complaintSortBy}
              onChange={(e) =>
                setComplaintSortBy(e.target.value as typeof complaintSortBy)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              <option value="created_desc">Sort: Newest First</option>
              <option value="created_asc">Sort: Oldest First</option>
              <option value="id_desc">Sort: Complaint ID Desc</option>
              <option value="order_desc">Sort: Order ID Desc</option>
            </select>
          </div>

          {visibleComplaints.length === 0 ? (
            <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
              No complaints found for Store #{storeId}.
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {visibleComplaints.map((c) => (
                <article
                  key={c.complaint_id}
                  className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-6"
                >
                  <div className="flex flex-wrap justify-between items-center gap-3 pb-3 border-b border-[var(--border)] mb-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-lg font-extrabold text-[var(--accent)]">
                        Complaint #{c.complaint_id}
                      </span>
                      <span className="text-[11px] font-extrabold uppercase px-2.5 py-0.5 rounded-full bg-[var(--info)] text-white">
                        {c.type}
                      </span>
                      <span className="text-xs font-bold text-[var(--brand-ink)]">
                        Order #{c.order_id} • Customer #{c.customer_id}
                      </span>
                      <span className="text-xs text-[var(--muted)]">
                        • {new Date(c.created_at).toLocaleString("vi-VN")}
                      </span>
                    </div>

                    <div className="flex items-center gap-2">
                      <span
                        className={`text-xs font-extrabold uppercase px-3 py-1 rounded-full ${getProcessBadgeClass(
                          c.status
                        )}`}
                      >
                        {c.status}
                      </span>

                      {(c.type !== "refund" || c.status === "pending") && (
                        <>
                          <button
                            type="button" disabled={action.busy}
                            onClick={() => { void action.run(() => reviewComplaint(c.complaint_id, "approved")); }}
                            className="bg-[#166534] text-white border-none rounded-full px-4 py-1.5 text-xs font-extrabold cursor-pointer hover:opacity-90"
                          >
                            Approve
                          </button>
                          <button
                            type="button" disabled={action.busy}
                            onClick={() => { void action.run(() => reviewComplaint(c.complaint_id, "rejected")); }}
                            className="bg-[var(--accent-button)] text-white border-none rounded-full px-4 py-1.5 text-xs font-extrabold cursor-pointer hover:opacity-90"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  <p className="text-sm text-[var(--ink)] bg-[var(--surface)] border border-[var(--border)] rounded-xl p-3.5">
                    {c.description}
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {/* ================= TAB 3: REFUND TRANSACTIONS ================= */}
      {activeTab === "refunds" && (
        <section>
          <div className="flex flex-wrap gap-3 mb-6">
            <select
              value={refundStatusFilter}
              onChange={(e) =>
                setRefundStatusFilter(e.target.value as "all" | ProcessStatus)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              {PROCESS_STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  Refund Status: {st.toUpperCase()}
                </option>
              ))}
            </select>
            <select
              value={refundSortBy}
              onChange={(e) =>
                setRefundSortBy(e.target.value as typeof refundSortBy)
              }
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)]"
            >
              <option value="created_desc">Sort: Newest First</option>
              <option value="amount_desc">Sort: Amount High → Low</option>
              <option value="amount_asc">Sort: Amount Low → High</option>
            </select>
          </div>

          {visibleRefunds.length === 0 ? (
            <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
              No refund requests or transactions found for Store #{storeId}.
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              {visibleRefunds.map((c) => {
                const tx = c.refund_transaction;
                const amount = tx?.amount_vnd ?? c.amount_vnd ?? "0.00";

                return (
                  <article
                    key={c.complaint_id}
                    className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-6 flex flex-wrap justify-between items-center gap-4"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2.5 mb-1">
                        <span className="text-lg font-extrabold text-[var(--accent)]">
                          {tx
                            ? `Refund Tx #${tx.refund_transaction_id}`
                            : `Refund Request #${c.complaint_id}`}
                        </span>
                        <span className="text-xs font-bold text-[var(--brand-ink)]">
                          Complaint #{c.complaint_id} • Order #{c.order_id} •
                          Customer #{c.customer_id}
                        </span>
                      </div>
                      <p className="text-base font-extrabold text-[var(--ink)]">
                        Amount: {formatMoney(amount)}
                      </p>
                      <p className="text-xs text-[var(--muted)] mt-0.5">
                        Requested:{" "}
                        {new Date(c.created_at).toLocaleString("vi-VN")}
                        {tx
                          ? ` • complaint_refund_id: #${tx.complaint_refund_id}`
                          : ""}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5">
                      <span
                        className={`text-xs font-extrabold uppercase px-3.5 py-1.5 rounded-full ${getProcessBadgeClass(
                          c.status
                        )}`}
                      >
                        {c.status}
                      </span>

                      {c.status === "pending" && (
                        <>
                          <button
                            type="button" disabled={action.busy}
                            onClick={() => { void action.run(() => reviewComplaint(c.complaint_id, "approved")); }}
                            className="bg-[#166534] text-white border-none rounded-full px-4 py-1.5 text-xs font-extrabold cursor-pointer hover:opacity-90"
                          >
                            Approve Refund
                          </button>
                          <button
                            type="button" disabled={action.busy}
                            onClick={() => { void action.run(() => reviewComplaint(c.complaint_id, "rejected")); }}
                            className="bg-[var(--accent-button)] text-white border-none rounded-full px-4 py-1.5 text-xs font-extrabold cursor-pointer hover:opacity-90"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* ================= TAB 4: MY STORE ITEMS (CRUD) ================= */}
      {activeTab === "items" && (
        <section>
          <div className="flex flex-wrap justify-between items-center gap-3 mb-6">
            <input
              type="text"
              value={itemSearch}
              onChange={(e) => setItemSearch(e.target.value)}
              placeholder={`Search items in Store #${storeId}...`}
              className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-sm outline-none focus:border-[var(--accent)] min-w-[240px]"
            />
            <span className="text-xs font-extrabold text-[var(--muted)]">
              Showing items belonging to Store #{storeId} only
            </span>
          </div>

          {visibleItems.length === 0 ? (
            <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
              No items in Store #{storeId} yet. Click{" "}
              <strong>+ ADD NEW ITEM</strong> to create one.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {visibleItems.map((item) => (
                <article
                  key={item.item_id}
                  className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-4 flex flex-col gap-3"
                >
                  <div className="w-full h-48 bg-[var(--surface)] rounded-xl overflow-hidden border border-[var(--border)] flex items-center justify-center">
                    <img
                      src={item.img}
                      alt={item.name}
                      className="w-full h-full object-contain"
                    />
                  </div>

                  <div>
                    <p className="text-xs font-bold text-[var(--muted)]">
                      Item #{item.item_id} • Store #{item.store_id} •{" "}
                      {item.gender?.toUpperCase() || "UNCLASSIFIED"} / {item.cat?.toUpperCase() || "UNCLASSIFIED"}
                    </p>
                    <h3 className="text-base font-extrabold text-[var(--ink)]">
                      {item.name}
                    </h3>
                    <p className="text-sm font-extrabold text-[var(--accent)] mt-1">
                      {formatMoney(item.current_price_vnd)}
                    </p>
                    <p className="text-xs font-bold text-[var(--brand-ink)]">
                      Stock: {item.stock_quantity}
                    </p>
                  </div>

                  <div className="flex gap-2 mt-auto pt-2 border-t border-[var(--border)]">
                    <button
                      type="button" disabled={action.busy}
                      onClick={() => openEditItemModal(item)}
                      className="flex-1 bg-[var(--surface-muted)] text-[var(--brand-ink)] border-none rounded-full py-2 text-xs font-extrabold cursor-pointer hover:bg-[var(--surface-muted)]"
                    >
                      Edit
                    </button>
                    <button
                      type="button" disabled={action.busy}
                      onClick={() => {
                        if (window.confirm(`Delete "${item.name}"?`)) {
                          void action.run(() => deleteItem(item.item_id)); // Surface historical order conflicts.
                        }
                      }}
                      className="flex-1 bg-transparent text-[var(--accent)] border border-[var(--accent)] rounded-full py-2 text-xs font-extrabold cursor-pointer hover:bg-[var(--accent-button)] hover:text-white"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {/* ================= MODAL: CREATE / EDIT ITEM ================= */}
      {isItemModalOpen && (
        <div
          onClick={(e) => {
            if (e.target === e.currentTarget) setIsItemModalOpen(false);
          }}
          className="fixed inset-0 bg-black/55 z-[2000] flex items-center justify-center p-5"
        >
          <div className="bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] w-full max-w-[500px] max-h-[88vh] overflow-y-auto px-7 py-8">
            <button
              type="button" disabled={action.busy}
              onClick={() => setIsItemModalOpen(false)}
              className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer"
            >
              &times;
            </button>

            <h2 className="text-[var(--accent)] text-2xl font-extrabold">
              {editingItem
                ? `Edit Item #${editingItem.item_id}`
                : `Add New Item (Store #${storeId})`}
            </h2>
            <hr className="border-t border-[var(--border)] my-4" />

            <form onSubmit={handleSaveItem} className="flex flex-col gap-3.5"><ActionNotice busy={action.busy} error={action.error} /><fieldset disabled={action.busy} className="contents">
              <div className="flex flex-col gap-1">
                <label className="text-xs font-bold text-[var(--brand-ink)]">
                  Item Name *
                </label>
                <input
                  type="text"
                  value={itemName}
                  onChange={(e) => setItemName(e.target.value)}
                  placeholder="Cotton Tee S14-1"
                  required
                  className="px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm"
                />
              </div>

              <p className="text-xs text-[var(--muted)]">Category and gender come from the item name prefix, for example Cotton Tee. They are not separate stored fields.</p>
              <div className="grid grid-cols-2 gap-3">
                <div className="flex flex-col gap-1">
                  <label className="text-xs font-bold text-[var(--brand-ink)]">
                    Price (VND) *
                  </label>
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    value={itemPrice}
                    onChange={(e) => setItemPrice(e.target.value)}
                    required
                    className="px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label className="text-xs font-bold text-[var(--brand-ink)]">
                    Stock Quantity *
                  </label>
                  <input
                    type="number"
                    min={0}
                    value={itemStock}
                    onChange={(e) => setItemStock(e.target.value)}
                    required
                    className="px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm"
                  />
                </div>
              </div>

              <label className="text-xs font-bold">Image URL (optional)<input type="text" value={itemImageUrl} onChange={(event) => setItemImageUrl(event.target.value)} placeholder="https://... or /images/..." className="mt-2 block w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface)] p-3" /></label>
              <img src={itemImageUrl || imageFor(editingItem?.cat || null)} alt="Item image preview" className="h-20 w-20 rounded-lg object-contain" />

              <button
                type="submit"
                className="mt-2 bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
              >
                {editingItem ? "SAVE CHANGES" : "ADD ITEM"}
              </button>
            </fieldset></form>
          </div>
        </div>
      )}
    </main>
  );
}

export default SellerPage;
