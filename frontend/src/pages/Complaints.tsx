import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAction } from "../hooks/useAction"; // Keep failed submissions open.
import { ActionNotice } from "../components/ActionNotice"; // Display safe service errors.
import { DetailsModal } from "../components/DetailsModal"; // Inspect actual complaint details.
import { complaintApi } from "../lib/api"; // Use the detail endpoint.
import { formatMoney } from "../lib/money"; // Keep refund money exact.
import { useStore } from "../context/StoreContext";
import type { ComplaintRecord, ComplaintType, OrderRecord, ProcessStatus } from "../types"; // Type the complaint-specific order selector.

type TypeFilter = "all" | ComplaintType;
type StatusFilter = "all" | ProcessStatus;

const TYPE_TABS: { value: TypeFilter; label: string }[] = [
  { value: "all", label: "All Requests" },
  { value: "refund", label: "Refund" },
  { value: "delivery", label: "Delivery" },
  { value: "others", label: "Others" },
];

const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All Statuses" },
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "error", label: "Error" },
];

const TYPE_LABELS: Record<ComplaintType, string> = {
  refund: "Refund",
  delivery: "Delivery",
  others: "Others",
};

function getStatusBadgeClass(status: ProcessStatus): string {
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

export function ComplaintsPage() {
  const { account, orders, complaints, submitComplaint, openAuthModal } =
    useStore();

  const action = useAction(); // Serialize complaint submissions and detail reads.
  const [details, setDetails] = useState<ComplaintRecord | null>(null); // Hold verified details.
  const [newDeliveryAddress, setNewDeliveryAddress] = useState(""); // Preserve optional delivery subtype data.
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("all");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedOrderId, setSelectedOrderId] = useState<string>("");
  const [complaintType, setComplaintType] = useState<ComplaintType>("refund");
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState("");
  const [searchParams, setSearchParams] = useSearchParams();

  const isCustomer =
    account?.role === "customer" && account.customer_id !== null;
  const customerId = account?.customer_id;

  const eligibleOrders: OrderRecord[] = useMemo((): OrderRecord[] => { // Apply refund eligibility only to refund selections.
    if (!isCustomer || customerId == null) return []; // Never mix account records.
    return orders.filter((order: OrderRecord): boolean => { // The backend rechecks eligibility when writing.
      if (order.customer_id !== customerId) return false; // Keep every type account scoped.
      if (complaintType !== "refund") return true; // Delivery and other complaints accept every order status.
      const allowedStatus: boolean = order.status === "delivered" || order.status === "delivered_complaint"; // Match POL-RF-001.
      const activeRefund: boolean = complaints.some((complaint: ComplaintRecord): boolean => complaint.order_id === order.order_id && complaint.type === "refund" && (complaint.status === "pending" || complaint.status === "approved")); // Exclude known active refunds.
      return allowedStatus && !activeRefund; // Keep all three refund conditions together.
    }); // Preserve backend order records without mutation.
  }, [orders, complaints, isCustomer, customerId, complaintType]); // Recompute when a review or type changes.

  useEffect((): void => { // Clear or replace an order that becomes ineligible after type switching.
    if (isModalOpen && !eligibleOrders.some((order: OrderRecord): boolean => String(order.order_id) === selectedOrderId)) { // Preserve valid selections.
      setSelectedOrderId(eligibleOrders.length ? String(eligibleOrders[0].order_id) : ""); // Never submit a stale order selection.
    } // Keep an empty selector when no order qualifies.
  }, [eligibleOrders, isModalOpen, selectedOrderId]); // Refresh only the selection affected by eligibility.

  // Tự động mở modal & chọn sẵn order_id khi đi từ nút "Make a Complaint" trên OrdersPage
  useEffect(() => {
    const orderIdParam = searchParams.get("order_id");
    if (!orderIdParam || !isCustomer) return;

    const matched = orders.find(
      (o) => o.customer_id === customerId && String(o.order_id) === orderIdParam
    );
    if (matched) {
      setFormError("");
      setDescription("");
      const activeRefund: boolean = complaints.some((complaint: ComplaintRecord): boolean => complaint.order_id === matched.order_id && complaint.type === "refund" && (complaint.status === "pending" || complaint.status === "approved")); // Keep known active refunds out of the initial selection.
      const canRefund: boolean = (matched.status === "delivered" || matched.status === "delivered_complaint") && !activeRefund; // Prefer the refund form when it is eligible.
      setComplaintType(canRefund ? "refund" : "delivery"); // Every other owned order still supports a non-refund complaint.
      setSelectedOrderId(String(matched.order_id));
      setIsModalOpen(true);
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, isCustomer, customerId, orders, complaints, setSearchParams]); // Do not gate deep links on refund eligibility.

  const customerComplaints = useMemo(() => {
    if (!isCustomer || customerId == null) return [];
    return complaints
      .filter((c) => c.customer_id === customerId)
      .filter((c) => (typeFilter === "all" ? true : c.type === typeFilter))
      .filter((c) =>
        statusFilter === "all" ? true : c.status === statusFilter
      )
      .sort(
        (a, b) =>
          new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      );
  }, [complaints, isCustomer, customerId, typeFilter, statusFilter]);

  const openCreateModal = () => {
    if (!isCustomer) {
      openAuthModal();
      return;
    }
    setFormError(""); action.clear(); setNewDeliveryAddress("");
    setDescription("");
    setComplaintType("refund");
    setSelectedOrderId(
      eligibleOrders.length > 0
        ? String(eligibleOrders[0].order_id)
        : ""
    );
    setIsModalOpen(true);
  };

  const handleCreateSubmit = async (event: FormEvent): Promise<void> => { // Submit a deterministic complaint form.
    event.preventDefault(); setFormError(""); // Preserve entered values on failure.
    if (!isCustomer) { setFormError("Log in as a customer to submit a complaint."); return; } // Do not invent identity.
    if (!eligibleOrders.some((order: OrderRecord): boolean => String(order.order_id) === selectedOrderId)) { setFormError("Select an eligible order for this complaint type."); return; } // Reject stale or empty selections before submission.
    const result = await action.run(() => submitComplaint({ order_id: Number(selectedOrderId), type: complaintType, description: description.trim(), new_delivery_address: complaintType === "delivery" ? newDeliveryAddress.trim() || null : null })); // Let the backend enforce refund policy and account ownership.
    if (result.ok) { setIsModalOpen(false); setNewDeliveryAddress(""); } // Close only after the complete transaction commits.
  }; // End complaint submission.

  return (
    <main className="bg-[var(--surface)] px-6 md:px-16 pt-12 pb-24 min-h-[75vh]">
      {!isModalOpen && <ActionNotice busy={action.busy} error={action.error} />}
      <DetailsModal record={details} onClose={() => setDetails(null)} />
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <div>
          <h1 className="text-[var(--accent)] text-[38px] font-extrabold">
            Complaints &amp; Refunds
          </h1>
          <p className="text-sm text-[var(--muted)] font-bold mt-1">
            {isCustomer
              ? `${account.name} (#${customerId}) • All submitted complaints and refund requests`
              : "Log in as a customer to view and submit complaints or refund requests"}
          </p>
        </div>

        <button
          type="button"
          onClick={openCreateModal}
          className="bg-[var(--accent-button)] text-white border-none rounded-full px-6 py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
        >
          + SUBMIT COMPLAINT / REFUND
        </button>
      </div>

      <hr className="border-t border-[var(--border-strong)] mb-7" />

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-8">
        <div className="flex flex-wrap gap-2">
          {TYPE_TABS.map((tab) => {
            const active = typeFilter === tab.value;
            return (
              <button
                key={tab.value}
                type="button"
                onClick={() => setTypeFilter(tab.value)}
                className={`px-4 py-2 rounded-full text-xs font-extrabold border transition cursor-pointer ${
                  active
                    ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                    : "bg-[var(--canvas)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        <div className="flex items-center gap-2">
          <label
            htmlFor="complaint-status-filter"
            className="text-xs font-extrabold text-[var(--brand-ink)]"
          >
            Status:
          </label>
          <select
            id="complaint-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
            className="px-3.5 py-2 border border-[var(--border-strong)] rounded-xl bg-[var(--canvas)] text-xs font-extrabold text-[var(--brand-ink)] outline-none focus:border-[var(--accent)]"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!isCustomer ? (
        <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
          <p>
            Please log in as a customer to view your complaints and refund
            requests.
          </p>
          <button
            type="button"
            onClick={(): void => openAuthModal()}
            className="mt-5 bg-[var(--accent-button)] text-white border-none rounded-full py-3 px-8 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
          >
            LOG IN / REGISTER
          </button>
        </div>
      ) : customerComplaints.length === 0 ? (
        <div className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-10 text-center text-[var(--brand-ink)] font-bold">
          <p>No complaints or refund records found.</p>
          <div className="flex flex-wrap justify-center gap-3 mt-5">
            <button
              type="button"
              onClick={openCreateModal}
              className="bg-[var(--accent-button)] text-white border-none rounded-full py-3 px-7 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
            >
              SUBMIT NEW REQUEST
            </button>
            <Link
              to="/orders"
              className="inline-block bg-[var(--surface-muted)] text-[var(--brand-ink)] rounded-full py-3 px-7 text-sm font-extrabold hover:bg-[var(--border-strong)] transition"
            >
              VIEW MY ORDERS
            </Link>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-5">
          {customerComplaints.map((item) => {
            const isRefund = item.type === "refund";
            const tx = item.refund_transaction;
            const refundAmount = tx?.amount_vnd ?? item.amount_vnd ?? "0.00";

            return (
              <article
                key={item.complaint_id}
                className="bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl px-6 sm:px-7 py-6"
              >
                <div className="flex flex-wrap justify-between items-center gap-3 pb-3.5 border-b border-[var(--border)] mb-4">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="text-lg font-extrabold text-[var(--accent)]">
                      Complaint #{item.complaint_id}
                    </span>
                    <button type="button" disabled={action.busy} className="text-xs font-bold text-[var(--accent)] underline" onClick={() => { void action.run(() => complaintApi.detail(item.complaint_id)).then((result) => { if (result.ok) setDetails(result.value); }); }}>View details</button>

                    <span
                      className={`text-[11px] font-extrabold uppercase px-3 py-1 rounded-full ${
                        isRefund
                          ? "bg-[var(--info)] text-white"
                          : "bg-[var(--surface-muted)] text-[var(--brand-ink)]"
                      }`}
                    >
                      {TYPE_LABELS[item.type]}
                    </span>

                    <span className="text-[13px] font-bold text-[var(--brand-ink)]">
                      • Order #{item.order_id}
                    </span>

                    <span className="text-xs text-[var(--muted)]">
                      • {new Date(item.created_at).toLocaleString("vi-VN")}
                    </span>
                  </div>

                  <span
                    className={`text-xs font-extrabold uppercase px-3.5 py-1.5 rounded-full ${getStatusBadgeClass(
                      item.status
                    )}`}
                  >
                    {item.status}
                  </span>
                </div>

                <div
                  className={`grid grid-cols-1 ${
                    isRefund ? "md:grid-cols-[1.4fr_1fr]" : ""
                  } gap-6 items-start`}
                >
                  <div>
                    <h4 className="text-xs font-extrabold text-[var(--info)] uppercase tracking-wider mb-1.5">
                      Description
                    </h4>
                    <p className="text-sm leading-relaxed text-[var(--ink)] bg-[var(--surface)] border border-[var(--border)] rounded-xl p-3.5">
                      {item.description}
                    </p>
                    {item.new_delivery_address && <p className="mt-3 text-sm">Requested delivery address: {item.new_delivery_address}</p>}
                  </div>

                  {isRefund && (
                    <div className="bg-[var(--surface)] border border-[var(--border-strong)] rounded-xl p-4">
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <h4 className="text-xs font-extrabold text-[var(--accent)] uppercase tracking-wider">
                          {tx
                            ? `Refund Tx #${tx.refund_transaction_id}`
                            : "Refund Request"}
                        </h4>
                        <span
                          className={`text-[11px] font-extrabold uppercase px-2.5 py-0.5 rounded-full ${getStatusBadgeClass(
                            item.status
                          )}`}
                        >
                          {item.status}
                        </span>
                      </div>

                      <p className="text-sm text-[var(--brand-ink)] font-bold">
                        Amount:{" "}
                        <span className="text-base font-extrabold text-[var(--accent)]">
                          {formatMoney(refundAmount)}
                        </span>
                      </p>
                      <p className="text-xs text-[var(--muted)] mt-1">
                        {tx
                          ? `Approved & recorded (complaint_refund_id #${tx.complaint_refund_id})`
                          : "Waiting for seller approval"}
                      </p>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Modal tạo mới Complaint / Refund */}
      {isModalOpen && (
        <div
          onClick={(e) => {
            if (e.target === e.currentTarget) setIsModalOpen(false);
          }}
          className="fixed inset-0 bg-black/55 z-[2000] flex items-center justify-center p-5"
        >
          <div className="bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] animate-pop-in w-full max-w-[520px] px-7 py-8">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer hover:text-[var(--accent)]"
              aria-label="Close complaint modal"
            >
              &times;
            </button>

            <h2 className="text-[var(--accent)] text-[24px] font-extrabold">
              Submit Complaint / Refund
            </h2>
            <hr className="border-t border-[var(--border)] my-4" />

              <form
                aria-label="Submit complaint"
                onSubmit={handleCreateSubmit}
                className="flex flex-col gap-3.5"
              ><ActionNotice busy={action.busy} error={action.error} /><fieldset disabled={action.busy} className="contents">
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="complaint-order" className="text-[13px] font-bold text-[var(--brand-ink)]">
                    Select Order *
                  </label>
                  <select
                    id="complaint-order"
                    value={selectedOrderId}
                    onChange={(e) => setSelectedOrderId(e.target.value)}
                    required
                    className="px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm outline-none focus:border-[var(--accent)]"
                  >
                    {eligibleOrders.length === 0 && <option value="">No eligible orders for this complaint type</option>}
                    {eligibleOrders.map((ord) => (
                      <option key={ord.order_id} value={ord.order_id}>
                        Order #{ord.order_id} —{" "}
                        {formatMoney(ord.total_amount_vnd)} (
                        {ord.status})
                      </option>
                    ))}
                  </select>
                </div>

                {eligibleOrders.length === 0 && <p role="status" className="text-sm text-[var(--muted)]">{complaintType === "refund" ? "Refunds require a delivered or delivered_complaint order without a pending or approved refund. You can choose Delivery or Other for another complaint." : "You have no orders available for this complaint."}</p>}
                <div className="flex flex-col gap-1.5">
                  <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                    Complaint Type *
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {(["refund", "delivery", "others"] as ComplaintType[]).map(
                      (t) => (
                        <button
                          key={t}
                          type="button"
                          onClick={() => setComplaintType(t)}
                          className={`py-2 px-3 rounded-lg border-[1.5px] text-xs font-extrabold cursor-pointer transition ${
                            complaintType === t
                              ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                              : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)]"
                          }`}
                        >
                          {TYPE_LABELS[t]}
                        </button>
                      )
                    )}
                  </div>
                </div>

                <div className="flex flex-col gap-1.5">
                  <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                    Description *
                  </label>
                  <textarea
                    rows={4}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Describe the issue with your order..."
                    required
                    className="px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm outline-none focus:border-[var(--accent)] resize-y"
                  />
                </div>

                {formError && (
                  <p className="text-xs font-bold text-[var(--accent)]">
                    {formError}
                  </p>
                )}

                {complaintType === "delivery" && <label className="text-sm font-bold">New delivery address (optional)<textarea value={newDeliveryAddress} onChange={(event) => setNewDeliveryAddress(event.target.value)} maxLength={500} className="mt-2 block w-full rounded-lg border border-[var(--border-strong)] p-3" /></label>}
                <button
                  type="submit"
                  disabled={eligibleOrders.length === 0}
                  className="mt-2 bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
                >
                  SUBMIT REQUEST
                </button>
              </fieldset></form>
          </div>
        </div>
      )}
    </main>
  );
}

export default ComplaintsPage;
