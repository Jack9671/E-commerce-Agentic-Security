import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import type { AddressLabel, OrderRecord, SavedAddress } from "../types";
import { useStore } from "../context/StoreContext";
import { formatMoney, orderPreview } from "../lib/money"; // Show the exact server-confirmed total before payment.
import { useAction } from "../hooks/useAction"; // Keep failed payment recoverable.
import { ActionNotice } from "./ActionNotice"; // Display safe service failures.
import { useVietnamAddress } from "../hooks/useVietnamAddress";

interface CheckoutModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const LABEL_OPTIONS: AddressLabel[] = ["Home", "Work", "Other"];
export function CheckoutModal({ isOpen, onClose }: CheckoutModalProps) {
  const {
    account,
    cartItem,
    createOrder,
    payOrder,
    clearCart,
    addresses,
    defaultAddress,
    addAddress,
    openAddressModal,
  } = useStore();
  const navigate = useNavigate();

  const [mode, setMode] = useState<"saved" | "new">("saved");
  const [selectedAddressId, setSelectedAddressId] = useState<number | null>(null);
  const [selectionError, setSelectionError] = useState("");

  // New / one-time shipping details fields
  const [receiverName, setReceiverName] = useState("");
  const [receiverPhone, setReceiverPhone] = useState("");
  const [newLabel, setNewLabel] = useState<AddressLabel>("Home");
  const [saveAsDefault, setSaveAsDefault] = useState(false);
  const [provinceCode, setProvinceCode] = useState<string | null>(null);
  const [provinceName, setProvinceName] = useState("");
  const [wardCode, setWardCode] = useState<string | null>(null);
  const [wardName, setWardName] = useState("");
  const [shipStreet, setShipStreet] = useState("");
  const [districtName, setDistrictName] = useState<string>(""); // Preserve optional district data in shipping snapshots.

  const action = useAction(); // Prevent repeated order creation and payment clicks.
  const [createdOrder, setCreatedOrder] = useState<OrderRecord | null>(null); // Retry payment against the same persisted order.

  const { provinces, wards, loadingProvinces, loadingWards, apiError } =
    useVietnamAddress(provinceCode);

  const resetNewFormFields = () => {
    setReceiverName("");
    setReceiverPhone("");
    setNewLabel("Home");
    setSaveAsDefault(false);
    setProvinceCode(null);
    setProvinceName("");
    setWardCode(null);
    setWardName("");
    setShipStreet("");
    setDistrictName(""); // Reset only the new shipping draft.
  };

  // Initialize shipping and pending-order state when the modal opens.
  useEffect(() => {
    if (!isOpen) return;
    setSelectionError("");
    setSaveAsDefault(false);
    setCreatedOrder(null); // A reopened dialog starts a new draft; existing pending orders remain on Orders.
    action.clear(); // Clear the previous submission error.

    if (defaultAddress) {
      setMode("saved");
      setSelectedAddressId(defaultAddress.address_id);
    } else if (addresses.length > 0) {
      setMode("saved");
      setSelectedAddressId(null);
    } else {
      setMode("new");
      setSelectedAddressId(null);
      resetNewFormFields();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  // Keep state synced if user edits AddressBookModal while CheckoutModal is open
  useEffect(() => {
    if (!isOpen) return;

    if (defaultAddress) {
      setSaveAsDefault(false);
    }

    if (addresses.length === 0) {
      setSelectedAddressId(null);
      setMode("new");
      return;
    }

    if (
      selectedAddressId !== null &&
      !addresses.some((a) => a.address_id === selectedAddressId)
    ) {
      setSelectedAddressId(defaultAddress?.address_id ?? null);
    } else if (selectedAddressId === null && defaultAddress && mode === "saved") {
      setSelectedAddressId(defaultAddress.address_id);
    }
  }, [isOpen, addresses, defaultAddress, selectedAddressId, mode]);

  // Auto-resolve provinceCode & wardCode when doing one-time edit on a saved address
  useEffect(() => {
    if (mode !== "new" || !provinceName || provinceCode || provinces.length === 0) {
      return;
    }
    const matched = provinces.find((p) => p.name === provinceName);
    if (matched) setProvinceCode(matched.code);
  }, [mode, provinceName, provinceCode, provinces]);

  useEffect(() => {
    if (mode !== "new" || !wardName || wardCode || wards.length === 0) {
      return;
    }
    const matched = wards.find((w) => w.name === wardName);
    if (matched) setWardCode(matched.code);
  }, [mode, wardName, wardCode, wards]);

  if (!isOpen || !cartItem) return null; // Never create an order from a fake default product.

  const selectedAddress: SavedAddress | null =
    addresses.find((a) => a.address_id === selectedAddressId) ?? null;

  const totalAmountVnd = createdOrder?.total_amount_vnd || orderPreview(cartItem.unit_price_vnd, cartItem.quantity); // Use the saved total after creation.

  const formatAddressLine = (addr: SavedAddress) =>
    [addr.street, addr.ward_name, addr.district_name, addr.province_name].filter(Boolean).join(", ");

  const openNewShippingForm = () => {
    resetNewFormFields();
    setSelectionError("");
    setMode("new");
  };

  const enterOneTimeEdit = (addr: SavedAddress) => {
    setReceiverName(addr.receiver_name);
    setReceiverPhone(addr.phone);
    setNewLabel(addr.label);
    setSaveAsDefault(false);
    const matchedProv = provinces.find((p) => p.name === addr.province_name);
    setProvinceCode(matchedProv?.code ?? null);
    setProvinceName(addr.province_name);
    setWardCode(null);
    setWardName(addr.ward_name);
    setShipStreet(addr.street);
    setDistrictName(addr.district_name || ""); // Retain district information during one-time edits.
    setSelectionError("");
    setMode("new");
  };

  const handleToggleSaveAsDefault = (checked: boolean) => {
    if (checked && defaultAddress) return;
    setSaveAsDefault(checked);
    if (checked && !receiverName.trim() && account?.name) {
      setReceiverName(account.name);
    }
  };

  const handleProvinceChange = (rawValue: string) => {
    const code = rawValue || null;
    const found = provinces.find((p) => p.code === code);
    setProvinceCode(code);
    setProvinceName(found?.name ?? "");
    setWardCode(null);
    setWardName("");
  };

  const handleWardChange = (rawValue: string) => {
    const code = rawValue || null;
    const found = wards.find((w) => w.code === code);
    setWardCode(code);
    setWardName(found?.name ?? "");
  };

  const handlePlaceOrder = async (event: FormEvent): Promise<void> => { // Create first, then pay the exact saved order.
    event.preventDefault(); setSelectionError(""); // Keep form values on failure.
    if (account?.role !== "customer") { setSelectionError("Log in as a customer to check out."); return; } // Never invent a customer identifier.
    if (createdOrder) { // Recover failed payment using the same order identifier.
      const result = await action.run(() => payOrder(createdOrder.order_id)); // Debit the stored order total once.
      if (result.ok) { clearCart(); onClose(); navigate("/orders"); } // Navigate only after confirmed payment.
      return; // Never create a second order while retrying payment.
    } // End pending-order recovery.
    let finalReceiverName = receiverName.trim(); // Use the edited one-time shipping fields by default.
    let finalReceiverPhone = receiverPhone.trim(); // Keep phone validation on both sides.
    let deliveryAddress = [shipStreet.trim(), wardName.trim(), districtName.trim(), provinceName.trim()].filter(Boolean).join(", "); // Snapshot all entered address fields.
    if (mode === "saved" && addresses.length > 0) { // Select only an address returned for this customer.
      if (!selectedAddress) { setSelectionError("Select a delivery address or enter new shipping details."); return; } // Keep the form open for correction.
      finalReceiverName = selectedAddress.receiver_name; finalReceiverPhone = selectedAddress.phone; deliveryAddress = formatAddressLine(selectedAddress); // Preserve the saved receiver fields.
    } // End address selection.
    const result = await action.run(async () => { // Do not retry an uncertain create request automatically.
      if (mode === "new" && saveAsDefault && !defaultAddress) await addAddress({ label: newLabel, is_default: true, receiver_name: finalReceiverName, phone: finalReceiverPhone, province_name: provinceName.trim(), district_name: districtName.trim() || null, ward_name: wardName.trim(), street: shipStreet.trim() }); // Save only when explicitly requested.
      return createOrder({ receiver_name: finalReceiverName, receiver_phone: finalReceiverPhone, delivery_address: deliveryAddress, items: [{ item_id: cartItem.item_id, quantity: cartItem.quantity }] }); // Send no amounts or ownership identifiers.
    }); // End one create operation.
    if (result.ok) setCreatedOrder(result.value); // Display the backend-confirmed total before spending the wallet.
  }; // End checkout submission.

  const inputClass =
    "px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm outline-none focus:border-[var(--accent)] disabled:bg-[var(--surface-soft)] disabled:text-[var(--muted)]";

  const isSavedMode = mode === "saved" && addresses.length > 0;

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 bg-black/55 z-[2000] flex items-center justify-center p-5"
    >
      <div role="dialog" aria-modal="true" aria-label="Checkout"
        className={`bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] animate-pop-in w-[92vw] ${
          isSavedMode ? "max-w-[600px]" : "max-w-[660px]"
        } max-h-[88vh] overflow-y-auto px-6 sm:px-9 py-8`}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer hover:text-[var(--accent)]"
          aria-label="Close checkout modal"
        >
          &times;
        </button>

        <h2 className="text-[var(--accent)] text-[26px] font-extrabold">
          Checkout Information
        </h2>
        <hr className="border-t border-[var(--border)] my-5" />

        <form onSubmit={handlePlaceOrder}>
          <ActionNotice busy={action.busy} error={action.error || selectionError} />
          <fieldset disabled={action.busy || Boolean(createdOrder)} className="contents">
          {isSavedMode ? (
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <h3 className="text-[var(--accent)] text-[17px] font-extrabold">
                  {defaultAddress ? "Delivery Address" : "Select Delivery Address"}
                </h3>
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={openNewShippingForm}
                    className="text-xs font-extrabold text-[var(--info)] hover:underline cursor-pointer bg-transparent border-none"
                  >
                    + Enter New Info
                  </button>
                  <button
                    type="button"
                    onClick={openAddressModal}
                    className="text-xs font-extrabold text-[var(--brand-ink)] hover:text-[var(--accent)] cursor-pointer bg-transparent border-none"
                  >
                    Manage Addresses
                  </button>
                </div>
              </div>

              {!defaultAddress && (
                <p className="text-xs font-bold text-[var(--muted)] mb-3">
                  No default address is set. Please select a saved address below
                  or enter new delivery details.
                </p>
              )}

              <div className="flex flex-col gap-2.5 mb-3">
                {addresses.map((addr) => {
                  const isSelected = addr.address_id === selectedAddressId;
                  return (
                    <div
                      key={addr.address_id}
                      onClick={() => {
                        setSelectedAddressId(addr.address_id);
                        setSelectionError("");
                      }}
                      className={`bg-[var(--surface)] border rounded-[10px] p-4 cursor-pointer transition-colors ${
                        isSelected
                          ? "border-[var(--accent)] ring-1 ring-[#A62626]/20"
                          : "border-[var(--border-strong)] hover:border-[var(--accent)]"
                      }`}
                    >
                      <div className="flex items-start gap-3">
                        <input
                          type="radio"
                          name="selectedAddress"
                          checked={isSelected}
                          onChange={() => {
                            setSelectedAddressId(addr.address_id);
                            setSelectionError("");
                          }}
                          className="accent-[#A62626] w-4 h-4 mt-1 shrink-0 cursor-pointer"
                        />

                        <div className="flex-1 min-w-0">
                          <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                            <div className="flex items-center gap-2">
                              <span className="bg-[var(--surface-muted)] text-[var(--brand-ink)] text-[11px] font-extrabold uppercase px-2.5 py-0.5 rounded-full">
                                {addr.label}
                              </span>
                              {addr.is_default && (
                                <span className="bg-[var(--accent-button)] text-white text-[11px] font-extrabold uppercase px-2.5 py-0.5 rounded-full">
                                  Default
                                </span>
                              )}
                            </div>

                            {isSelected && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  enterOneTimeEdit(addr);
                                }}
                                className="text-xs font-extrabold text-[var(--info)] hover:underline cursor-pointer bg-transparent border-none"
                              >
                                Edit for this order only
                              </button>
                            )}
                          </div>

                          <p className="text-sm font-bold text-[var(--ink)]">
                            {addr.receiver_name}{" "}
                            <span className="font-normal text-[var(--muted)]">
                              ({addr.phone})
                            </span>
                          </p>
                          <p className="text-[13px] text-[var(--brand-ink)] mt-1">
                            {formatAddressLine(addr)}
                          </p>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {selectionError && (
                <p className="text-xs font-bold text-[var(--accent)] mt-2">
                  {selectionError}
                </p>
              )}
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <p className="text-xs font-bold text-[var(--muted)]">
                  {addresses.length === 0
                    ? "You have no saved delivery address yet. Please add your delivery details below."
                    : "Enter new shipping details for this order."}
                </p>
                <div className="flex items-center gap-3">
                  {addresses.length > 0 && (
                    <button
                      type="button"
                      onClick={() => {
                        setMode("saved");
                        setSelectionError("");
                      }}
                      className="text-xs font-extrabold text-[var(--info)] hover:underline cursor-pointer bg-transparent border-none"
                    >
                      &larr; Select saved address
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={openAddressModal}
                    className="text-xs font-extrabold text-[var(--brand-ink)] hover:text-[var(--accent)] cursor-pointer bg-transparent border-none"
                  >
                    + Open Address Book
                  </button>
                </div>
              </div>

              <div>
                <h3 className="text-[var(--accent)] text-[17px] font-extrabold mb-3">
                  Receiver&apos;s Details
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div className="flex flex-col mb-3 gap-1.5">
                    <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                      Receiver Name *
                    </label>
                    <input
                      type="text"
                      value={receiverName}
                      onChange={(e) => setReceiverName(e.target.value)}
                      placeholder="Nguyen Van A"
                      required
                      className={inputClass}
                    />
                  </div>
                  <div className="flex flex-col mb-3 gap-1.5">
                    <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                      Phone Number (10 digits) *
                    </label>
                    <input
                      type="tel"
                      value={receiverPhone}
                      onChange={(e) =>
                        setReceiverPhone(
                          e.target.value.replace(/\D/g, "").slice(0, 10)
                        )
                      }
                      placeholder="0901234567"
                      maxLength={10}
                      pattern="[0-9]{10}"
                      title="Phone number must be exactly 10 digits"
                      required
                      className={inputClass}
                    />
                  </div>
                </div>
              </div>

              <hr className="border-t border-[var(--border)] my-5" />

              <div>
                <h3 className="text-[var(--accent)] text-[17px] font-extrabold mb-3">
                  Shipping Details
                </h3>

                {!apiError ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <div className="flex flex-col mb-3 gap-1.5">
                      <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                        City / Province *
                      </label>
                      <select
                        value={provinceCode ?? ""}
                        onChange={(e) => handleProvinceChange(e.target.value)}
                        disabled={loadingProvinces}
                        required
                        className={inputClass}
                      >
                        <option value="">
                          {loadingProvinces ? "Loading..." : "Select Province"}
                        </option>
                        {provinces.map((p) => (
                          <option key={p.code} value={p.code}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="flex flex-col mb-3 gap-1.5">
                      <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                        Ward / Commune *
                      </label>
                      <select
                        value={wardCode ?? ""}
                        onChange={(e) => handleWardChange(e.target.value)}
                        disabled={!provinceCode || loadingWards}
                        required
                        className={inputClass}
                      >
                        <option value="">
                          {loadingWards
                            ? "Loading..."
                            : "Select Ward / Commune"}
                        </option>
                        {wards.map((w) => (
                          <option key={w.code} value={w.code}>
                            {w.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <div className="flex flex-col mb-3 gap-1.5">
                      <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                        City / Province *
                      </label>
                      <input
                        type="text"
                        value={provinceName}
                        onChange={(e) => setProvinceName(e.target.value)}
                        placeholder="Ho Chi Minh City"
                        required
                        className={inputClass}
                      />
                    </div>
                    <div className="flex flex-col mb-3 gap-1.5">
                      <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                        Ward / Commune *
                      </label>
                      <input
                        type="text"
                        value={wardName}
                        onChange={(e) => setWardName(e.target.value)}
                        placeholder="Saigon Ward"
                        required
                        className={inputClass}
                      />
                    </div>
                  </div>
                )}

                <div className="flex flex-col mb-4 gap-1.5">
                  <label htmlFor="checkout-district" className="text-[13px] font-bold text-[var(--brand-ink)]">District (optional)</label>
                  <input id="checkout-district" type="text" value={districtName} onChange={(event) => setDistrictName(event.target.value)} placeholder="District (optional)" maxLength={100} className={inputClass} />
                </div>
                <div className="flex flex-col mb-4 gap-1.5">
                  <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                    Street &amp; House Number *
                  </label>
                  <input
                    type="text"
                    value={shipStreet}
                    onChange={(e) => setShipStreet(e.target.value)}
                    placeholder="House number, street..."
                    required
                    className={inputClass}
                  />
                </div>

                <div className="bg-[var(--surface)] border border-[var(--border-strong)] rounded-[10px] p-3.5">
                  <label
                    className={`flex items-center gap-2.5 text-[13px] font-bold ${
                      defaultAddress
                        ? "text-[var(--muted)] cursor-not-allowed"
                        : "text-[var(--brand-ink)] cursor-pointer"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={saveAsDefault}
                      disabled={Boolean(defaultAddress)}
                      onChange={(e) =>
                        handleToggleSaveAsDefault(e.target.checked)
                      }
                      className="accent-[#A62626] w-4 h-4 cursor-pointer disabled:cursor-not-allowed"
                    />
                    <span>Save this shipping info as my default address</span>
                  </label>

                  {defaultAddress && (
                    <p className="text-xs text-[var(--muted)] mt-1.5 pl-6">
                      You already have a default address. Turn it off in My
                      Addresses first to save a new default.
                    </p>
                  )}

                  {saveAsDefault && !defaultAddress && (
                    <div className="mt-3 pl-6">
                      <span className="block text-xs font-bold text-[var(--brand-ink)] mb-1.5">
                        Address Label:
                      </span>
                      <div className="flex flex-wrap gap-2">
                        {LABEL_OPTIONS.map((opt) => (
                          <button
                            key={opt}
                            type="button"
                            onClick={() => setNewLabel(opt)}
                            className={`px-3 py-1 rounded-lg border text-xs font-extrabold cursor-pointer transition-colors ${
                              newLabel === opt
                                ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                                : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)]"
                            }`}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          <hr className="border-t border-[var(--border)] my-5" />

          </fieldset>
          <section className="rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] p-5">
            <h3 className="mb-3 text-lg font-extrabold text-[var(--accent)]">Wallet payment</h3>
            <p data-testid="checkout-wallet">Wallet balance: <strong>{formatMoney(account?.wallet_balance_vnd)}</strong></p>
            {createdOrder ? <><p className="mt-2 font-bold">Order #{createdOrder.order_id} is pending.</p><p>Confirmed total: {formatMoney(createdOrder.total_amount_vnd)}</p><p className="mt-2 text-sm">Pay this order from your wallet. If payment fails, retry here or open Orders to pay or cancel it.</p><button type="button" onClick={() => { onClose(); navigate("/orders"); }} className="mt-3 font-bold text-[var(--accent)]">View pending order</button></> : <p className="mt-2 text-sm">Continue to create a pending order and confirm its total. Payment happens only when you choose PAY FROM WALLET.</p>}
          </section>

          <div className="mt-5 pt-4 border-t border-[var(--border-strong)] flex flex-col gap-3">
            <div className="flex justify-between items-center text-lg text-[var(--brand-ink)]">
              <span>Total Payment:</span>
              <strong className="text-2xl text-[var(--accent)]">
                {formatMoney(totalAmountVnd)}
              </strong>
            </div>
            <button type="submit" disabled={action.busy} className="mt-2 rounded-full bg-[var(--accent-button)] py-3 text-sm font-extrabold text-white disabled:opacity-50">
              {createdOrder ? "PAY FROM WALLET" : "CONTINUE TO PAYMENT"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
