import { useEffect, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom"; // Preserve the workspace when logging in from Optimaval.
import { useStore } from "../context/StoreContext";
import { useAction } from "../hooks/useAction"; // Handle pending submissions and safe failures.
import { ActionNotice } from "./ActionNotice"; // Preserve form values on failure.
import type { AccountRole } from "../types";

export function AuthModal() {
  const { isAuthModalOpen, authTab, authSource, closeAuthModal, login, register } = useStore();
  const navigate = useNavigate();
  const location = useLocation(); // Keep seller login on the assistant page when it originated there.

  const [activeTab, setActiveTab] = useState<"login" | "register">("login");
  const [role, setRole] = useState<AccountRole>("customer");

  // Login fields (không còn ô Store ID)
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  // Register fields
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regStoreName, setRegStoreName] = useState("");

  const action = useAction(); // Prevent duplicate credential submissions.

  useEffect((): void => { if (isAuthModalOpen) setActiveTab(authTab || "login"); }, [isAuthModalOpen, authTab]); // Opening Sign up selects registration directly.

  if (!isAuthModalOpen) return null;

  const handleLoginSubmit = async (event: FormEvent): Promise<void> => { // Verify real credentials for the chosen portal.
    event.preventDefault(); // Keep the existing modal open while waiting.
    const result = await action.run(() => login(loginEmail.trim(), loginPassword, role)); // Send the password to the backend.
    if (result.ok) { setLoginPassword(""); closeAuthModal(); if (result.value.role === "seller" && authSource !== "chat" && !location.pathname.startsWith("/optimaval") && location.pathname !== "/settings") navigate("/seller"); } // Close only after confirmed success.
  }; // End login.
  const handleRegisterSubmit = async (event: FormEvent): Promise<void> => { // Create the complete account aggregate on the backend.
    event.preventDefault(); // Do not navigate on a failed registration.
    const result = await action.run(() => register(regName.trim(), regEmail.trim(), regPassword, role, role === "seller" ? regStoreName.trim() : undefined)); // Never create account identifiers in the browser.
    if (result.ok) { setRegPassword(""); closeAuthModal(); if (result.value.role === "seller" && authSource !== "chat" && !location.pathname.startsWith("/optimaval") && location.pathname !== "/settings") navigate("/seller"); } // Show the real registered profile.
  }; // End registration.

  const inputClass =
    "px-3.5 py-2.5 border border-[var(--border-strong)] rounded-[10px] bg-[var(--surface)] text-sm outline-none focus:border-[var(--accent)]";

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) closeAuthModal();
      }}
      className="fixed inset-0 bg-black/55 z-[2000] flex items-center justify-center p-5"
    >
      <div role="dialog" aria-modal="true" aria-label="Account" className="bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] animate-pop-in w-full max-w-[420px] px-7 py-8">
        <button
          type="button"
          onClick={closeAuthModal}
          aria-label="Close authentication modal"
          className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer hover:text-[var(--accent)]"
        >
          &times;
        </button>

        <ActionNotice busy={action.busy} error={action.error} />
        {/* Tabs: Log In / Register */}
        <div className="flex gap-3 mb-5 border-b-2 border-[var(--border)]">
          <button
            type="button"
            onClick={() => { action.clear(); setActiveTab("login"); }}
            className={`px-4 py-2 text-base font-extrabold border-b-[3px] -mb-[2px] cursor-pointer transition ${
              activeTab === "login"
                ? "text-[var(--accent)] border-[var(--accent)]"
                : "text-[var(--muted)] border-transparent"
            }`}
          >
            Log In
          </button>
          <button
            type="button"
            onClick={() => { action.clear(); setActiveTab("register"); }}
            className={`px-4 py-2 text-base font-extrabold border-b-[3px] -mb-[2px] cursor-pointer transition ${
              activeTab === "register"
                ? "text-[var(--accent)] border-[var(--accent)]"
                : "text-[var(--muted)] border-transparent"
            }`}
          >
            Register
          </button>
        </div>

        {/* Role Selector: Customer vs Seller */}
        <div className="mb-4">
          <span className="block text-xs font-bold text-[var(--brand-ink)] mb-1.5">
            Account Role
          </span>
          <div className="grid grid-cols-2 gap-2">
            {(["customer", "seller"] as AccountRole[]).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => { action.clear(); setRole(r); }}
                className={`py-2 rounded-xl border-[1.5px] text-xs font-extrabold uppercase cursor-pointer transition ${
                  role === r
                    ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                    : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)]"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        {activeTab === "login" ? (
          <form onSubmit={handleLoginSubmit} className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Email
              </label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder={
                  role === "seller"
                    ? "seller14@commondays.vn"
                    : "customer@commondays.vn"
                }
                className={inputClass}
              />
            </div>

            <div className="flex flex-col gap-1">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Password
              </label>
              <input
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                placeholder="Enter your password"
                className={inputClass}
              />
            </div>

            <button
              type="submit"
              disabled={action.busy}
              className="mt-2 bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
            >
              {role === "seller" ? "LOG IN AS SELLER" : "LOG IN"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleRegisterSubmit} className="flex flex-col gap-3">
            <div className="flex flex-col gap-1">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Full Name
              </label>
              <input
                type="text"
                required
                value={regName}
                onChange={(e) => setRegName(e.target.value)}
                placeholder="Nguyen Van A"
                className={inputClass}
              />
            </div>

            {role === "seller" && (
              <div className="flex flex-col gap-1">
                <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                  Store Name
                </label>
                <input
                  type="text"
                  required
                  value={regStoreName}
                  onChange={(e) => setRegStoreName(e.target.value)}
                  placeholder="Common Days Official Shop"
                  className={inputClass}
                />
              </div>
            )}

            <div className="flex flex-col gap-1">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Email
              </label>
              <input
                type="email"
                required
                value={regEmail}
                onChange={(e) => setRegEmail(e.target.value)}
                placeholder="Enter your email"
                className={inputClass}
              />
            </div>

            <div className="flex flex-col gap-1">
              <label className="text-[13px] font-bold text-[var(--brand-ink)]">
                Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                maxLength={128}
                value={regPassword}
                onChange={(e) => setRegPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className={inputClass}
              />
            </div>

            <button
              type="submit"
              disabled={action.busy}
              className="mt-2 bg-[var(--accent-button)] text-white border-none rounded-full py-3 text-sm font-extrabold cursor-pointer hover:opacity-95 transition"
            >
              {role === "seller" ? "REGISTER AS SELLER" : "REGISTER"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
