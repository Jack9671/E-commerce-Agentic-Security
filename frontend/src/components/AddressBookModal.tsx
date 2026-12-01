import { useEffect, useState, type FormEvent } from "react";
import type { AddressLabel, SavedAddress } from "../types";
import { useAction } from "../hooks/useAction"; // Share pending and failure behavior.
import { ActionNotice } from "./ActionNotice"; // Keep address values on failed writes.
import { useStore } from "../context/StoreContext";
import { useVietnamAddress } from "../hooks/useVietnamAddress";

const LABEL_OPTIONS: AddressLabel[] = ["Home", "Work", "Other"];

export function AddressBookModal() {
  const {
    account,
    addresses,
    defaultAddress,
    addAddress,
    updateAddress,
    deleteAddress,
    setDefaultAddress,
    unsetDefaultAddress,
    isAddressModalOpen,
    closeAddressModal,
  } = useStore();

  const action = useAction(); // Serialize this dialog's mutations.
  const [mode, setMode] = useState<"list" | "form">("list");
  const [editingId, setEditingId] = useState<number | null>(null);

  const [label, setLabel] = useState<AddressLabel>("Home");
  const [isDefault, setIsDefault] = useState(false);
  const [receiverName, setReceiverName] = useState("");
  const [phone, setPhone] = useState("");
  const [provinceCode, setProvinceCode] = useState<string | null>(null);
  const [provinceName, setProvinceName] = useState("");
  const [wardCode, setWardCode] = useState<string | null>(null);
  const [wardName, setWardName] = useState("");
  const [street, setStreet] = useState("");
  const [districtName, setDistrictName] = useState<string>(""); // Preserve the schema's optional district during edits.

  const { provinces, wards, loadingProvinces, loadingWards, apiError } =
    useVietnamAddress(provinceCode);

  useEffect(() => {
    if (isAddressModalOpen) {
      setMode("list");
      setEditingId(null);
    }
  }, [isAddressModalOpen]);

  // Auto-resolve provinceCode from saved province_name when editing
  useEffect(() => {
    if (mode !== "form" || !provinceName || provinceCode || provinces.length === 0) {
      return;
    }
    const matched = provinces.find((p) => p.name === provinceName);
    if (matched) setProvinceCode(matched.code);
  }, [mode, provinceName, provinceCode, provinces]);

  // Auto-resolve wardCode from saved ward_name once wards load
  useEffect(() => {
    if (mode !== "form" || !wardName || wardCode || wards.length === 0) {
      return;
    }
    const matched = wards.find((w) => w.name === wardName);
    if (matched) setWardCode(matched.code);
  }, [mode, wardName, wardCode, wards]);

  if (!isAddressModalOpen) return null;

  const anotherDefaultExists = Boolean(
    defaultAddress && defaultAddress.address_id !== editingId
  );

  const openAddForm = () => {
    setEditingId(null);
    setLabel("Home");
    setIsDefault(false);
    setReceiverName("");
    setPhone("");
    setProvinceCode(null);
    setProvinceName("");
    setWardCode(null);
    setWardName("");
    setStreet("");
    setDistrictName(""); // A new address starts without a district.
    setMode("form");
  };

  const openEditForm = (addr: SavedAddress) => {
    setEditingId(addr.address_id);
    setLabel(addr.label);
    setIsDefault(addr.is_default);
    setReceiverName(addr.receiver_name);
    setPhone(addr.phone);
    const matchedProv = provinces.find((p) => p.name === addr.province_name);
    setProvinceCode(matchedProv?.code ?? null);
    setProvinceName(addr.province_name);
    setWardCode(null);
    setWardName(addr.ward_name);
    setStreet(addr.street);
    setDistrictName(addr.district_name || ""); // Do not erase an existing district when editing other fields.
    setMode("form");
  };

  const handleToggleDefault = (checked: boolean) => {
    if (checked && anotherDefaultExists) return;
    setIsDefault(checked);
    if (checked && !editingId && !receiverName.trim() && account?.name) {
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

  const handleDelete = (addressId: number): void => {
    if (!window.confirm("Delete this saved address?")) return;
    void action.run(() => deleteAddress(addressId)); // Display conflicts without losing the address list.
  };

  const handleSubmit = async (e: FormEvent): Promise<void> => {
    e.preventDefault();
    const payload = {
      label,
      is_default: anotherDefaultExists ? false : isDefault,
      receiver_name: receiverName.trim(),
      phone: phone.trim(),
      province_name: provinceName.trim(),
      district_name: districtName.trim() || null, // Persist optional district information.
      ward_name: wardName.trim(),
      street: street.trim(),
    };

    const result = await action.run(() => editingId !== null ? updateAddress(editingId, payload) : addAddress(payload)); // Save through the owned backend endpoint.
    if (result.ok) { setMode("list"); setEditingId(null); } // Keep the editor open when validation fails.
  }; // End address submission.

  const inputClass =
    "px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm outline-none focus:border-[var(--accent)] disabled:bg-[var(--surface-soft)] disabled:text-[var(--muted)]";

  const formatAddressLine = (addr: SavedAddress) =>
    [addr.street, addr.ward_name, addr.district_name, addr.province_name].filter(Boolean).join(", ");

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) closeAddressModal();
      }}
      className="fixed inset-0 bg-black/55 z-[2100] flex items-center justify-center p-5"
    >
      <div role="dialog" aria-modal="true" aria-label="My Addresses" className="bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] animate-pop-in w-[92vw] max-w-[660px] max-h-[88vh] overflow-y-auto px-6 sm:px-9 py-8">
        <ActionNotice busy={action.busy} error={action.error} />
        <button
          type="button"
          onClick={closeAddressModal}
          className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer hover:text-[var(--accent)]"
          aria-label="Close address book modal"
        >
          &times;
        </button>

        <div className="flex items-center justify-between gap-3 pr-8">
          <h2 className="text-[var(--accent)] text-[26px] font-extrabold">
            {mode === "list"
              ? "My Addresses"
              : editingId !== null
              ? "Edit Address"
              : "Add New Address"}
          </h2>

          {mode === "form" && (
            <button
              type="button"
              onClick={() => {
                setMode("list");
                setEditingId(null);
              }}
              className="text-[13px] font-extrabold text-[var(--brand-ink)] hover:text-[var(--accent)] cursor-pointer bg-transparent border-none"
            >
              &larr; Back to list
            </button>
          )}
        </div>

        <hr className="border-t border-[var(--border)] my-5" />

        {mode === "list" ? (
          <div className="flex flex-col gap-4">
            {defaultAddress && addresses.length > 1 && (
              <p className="text-xs font-bold text-[var(--muted)]">
                Only 1 default address is allowed. Turn off your current default
                address first if you want to set another one as default.
              </p>
            )}

            {addresses.length === 0 ? (
              <div className="bg-[var(--surface)] border border-[var(--border-strong)] rounded-[10px] p-6 text-center text-[var(--brand-ink)] text-sm font-bold">
                <p>You don&apos;t have any saved addresses yet.</p>
                <p className="text-xs font-normal text-[var(--muted)] mt-1">
                  Add an address here to select it quickly at checkout.
                </p>
              </div>
            ) : (
              addresses.map((addr) => {
                const blockedByAnotherDefault = Boolean(
                  defaultAddress && !addr.is_default
                );

                return (
                  <div
                    key={addr.address_id}
                    className={`bg-[var(--surface)] border rounded-[10px] p-4 transition-colors ${
                      addr.is_default ? "border-[var(--accent)]" : "border-[var(--border-strong)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <span className="bg-[var(--surface-muted)] text-[var(--brand-ink)] text-xs font-extrabold uppercase px-2.5 py-0.5 rounded-full">
                          {addr.label}
                        </span>
                        {addr.is_default && (
                          <span className="bg-[var(--accent-button)] text-white text-xs font-extrabold uppercase px-2.5 py-0.5 rounded-full">
                            Default
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-3 text-xs font-extrabold">
                        {addr.is_default ? (
                          <button
                            type="button"
                            disabled={action.busy}
                            onClick={() => { void action.run(() => unsetDefaultAddress(addr.address_id)); }}
                            className="text-[var(--brand-ink)] hover:text-[var(--accent)] hover:underline cursor-pointer bg-transparent border-none"
                          >
                            Turn off Default
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={blockedByAnotherDefault || action.busy}
                            onClick={() => { void action.run(() => setDefaultAddress(addr.address_id)); }}
                            title={
                              blockedByAnotherDefault
                                ? "Turn off the current default address first"
                                : "Set as default address"
                            }
                            className={`bg-transparent border-none ${
                              blockedByAnotherDefault
                                ? "text-[var(--muted)] cursor-not-allowed"
                                : "text-[var(--info)] hover:underline cursor-pointer"
                            }`}
                          >
                            Set as Default
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => openEditForm(addr)}
                          className="text-[var(--brand-ink)] hover:text-[var(--accent)] cursor-pointer bg-transparent border-none"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(addr.address_id)}
                          className="text-[var(--accent)] hover:underline cursor-pointer bg-transparent border-none"
                        >
                          Delete
                        </button>
                      </div>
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
                );
              })
            )}

            <button
              type="button"
              onClick={openAddForm}
              className="mt-2 bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
            >
              + ADD NEW ADDRESS
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit}><fieldset disabled={action.busy} className="contents">
            <div className="mb-4">
              <label className="block text-[13px] font-bold text-[var(--brand-ink)] mb-2">
                Address Label *
              </label>
              <div className="flex flex-wrap gap-2.5">
                {LABEL_OPTIONS.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setLabel(opt)}
                    className={`px-4 py-1.5 rounded-lg border-[1.5px] text-[13px] font-extrabold cursor-pointer transition-colors ${
                      label === opt
                        ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                        : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)]"
                    }`}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            </div>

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
                  value={phone}
                  onChange={(e) =>
                    setPhone(e.target.value.replace(/\D/g, "").slice(0, 10))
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

            <hr className="border-t border-[var(--border)] my-4" />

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
                      {loadingWards ? "Loading..." : "Select Ward / Commune"}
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
              <label htmlFor="address-district" className="text-[13px] font-bold text-[var(--brand-ink)]">District (optional)</label>
              <input id="address-district" type="text" value={districtName} onChange={(event) => setDistrictName(event.target.value)} placeholder="District (optional)" maxLength={100} className={inputClass} />
            </div>
            <div className="flex flex-col mb-4 gap-1.5">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Street &amp; House Number *
              </label>
              <input
                type="text"
                value={street}
                onChange={(e) => setStreet(e.target.value)}
                placeholder="House number, street name..."
                required
                className={inputClass}
              />
            </div>

            <div className="mb-5">
              <label
                className={`flex items-center gap-2.5 text-[13px] font-bold ${
                  anotherDefaultExists
                    ? "text-[var(--muted)] cursor-not-allowed"
                    : "text-[var(--brand-ink)] cursor-pointer"
                }`}
              >
                <input
                  type="checkbox"
                  checked={isDefault}
                  disabled={anotherDefaultExists}
                  onChange={(e) => handleToggleDefault(e.target.checked)}
                  className="accent-[#A62626] w-4 h-4 cursor-pointer disabled:cursor-not-allowed"
                />
                <span>Set as default address</span>
              </label>
              {anotherDefaultExists && (
                <p className="text-xs text-[var(--muted)] mt-1 pl-6">
                  Turn off your current default address first to set a new
                  default.
                </p>
              )}
            </div>

            <button
              type="submit"
              className="w-full bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
            >
              {editingId !== null ? "UPDATE ADDRESS" : "SAVE ADDRESS"}
            </button>
          </fieldset></form>
        )}
      </div>
    </div>
  );
}
