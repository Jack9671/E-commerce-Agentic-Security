import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Link,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import { formatMoney } from "../lib/money"; // Display the actual current wallet.
import { useStore } from "../context/StoreContext";
import { useTheme } from "../context/ThemeContext"; // Share the global light/dark preference.

export function Header() {
  const { theme, toggleTheme } = useTheme(); // Keep the switch available on every page.
  const headerRef = useRef<HTMLElement>(null); // Measure the responsive header for the assistant workspace.
  useEffect(() => { const measure = (): void => { document.documentElement.style.setProperty("--site-header-height", `${headerRef.current?.getBoundingClientRect().height || 69}px`); }; measure(); if (typeof ResizeObserver === "undefined") return; const observer = new ResizeObserver(measure); if (headerRef.current) observer.observe(headerRef.current); return (): void => observer.disconnect(); }, []); // Keep mobile drawers below the actual header.
  const { account, logout, openAuthModal, openAddressModal } = useStore();
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();

  const isProductsPage = location.pathname === "/products";
  const [searchInput, setSearchInput] = useState(() =>
    isProductsPage ? searchParams.get("q") || "" : ""
  );

  useEffect(() => {
    if (isProductsPage) {
      setSearchInput(searchParams.get("q") || "");
    } else {
      setSearchInput("");
    }
  }, [isProductsPage, searchParams]);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node)
      ) {
        setIsDropdownOpen(false);
      }
    }
    document.addEventListener("click", handleClickOutside);
    return () => document.removeEventListener("click", handleClickOutside);
  }, []);

  const handleSearchChange = (value: string) => {
    setSearchInput(value);
    if (isProductsPage) {
      const next = new URLSearchParams(searchParams);
      if (value.trim()) next.set("q", value);
      else next.delete("q");
      setSearchParams(next, { replace: true });
    }
  };

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    const keyword = searchInput.trim();
    if (isProductsPage) {
      const next = new URLSearchParams(searchParams);
      if (keyword) next.set("q", keyword);
      else next.delete("q");
      setSearchParams(next);
    } else if (keyword) {
      navigate(`/products?q=${encodeURIComponent(keyword)}`);
    } else {
      navigate("/products");
    }
  };

  const navLinkClass =
    "text-[var(--brand-ink)] font-bold text-[15px] cursor-pointer inline-flex items-center transition duration-200 hover:text-[var(--accent)] hover:scale-110";

  const iconBtnClass =
    "inline-flex items-center justify-center text-[var(--brand-ink)] cursor-pointer transition duration-200 hover:text-[var(--accent)] hover:scale-110";

  const isSeller = account?.role === "seller";

  return (
    <header ref={headerRef} className="flex flex-wrap items-center justify-between gap-4 px-6 md:px-12 py-4 bg-[var(--canvas)] border-b border-[var(--border)]">
      <nav className="flex items-center gap-6">
        <Link to="/" className="inline-flex items-center">
          <img
            src="/images/Logo.png"
            alt="Common Days Logo"
            className="w-9 h-9 object-contain block"
          />
        </Link>
        <Link to="/products?gender=women" className={navLinkClass}>
          Women
        </Link>
        <Link to="/products?gender=men" className={navLinkClass}>
          Men
        </Link>
      </nav>

      <form onSubmit={handleSearchSubmit} className="flex items-center gap-2.5">
        <input
          type="text"
          value={searchInput}
          onChange={(e) => handleSearchChange(e.target.value)}
          placeholder="What are you looking for?"
          className="bg-[var(--surface-muted)] border-none rounded-full px-[18px] py-2 w-56 sm:w-[300px] text-[13px] outline-none placeholder:text-[var(--muted)]"
        />
        <button type="submit" className={navLinkClass}>
          Search
        </button>
      </form>

      <div className="flex items-center gap-6">
        <button type="button" className="site-theme-toggle" aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`} title={`${theme === "light" ? "Dark" : "Light"} theme`} onClick={toggleTheme}>{theme === "light" ? "☾" : "☀"}</button>
        {/* CART ICON (Customer / Guest) */}
        {!isSeller && (
          <Link
            to="/cart"
            aria-label="Cart"
            title="Cart"
            className={iconBtnClass}
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.1"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="w-[22px] h-[22px]"
            >
              <circle cx="9" cy="21" r="1" />
              <circle cx="20" cy="21" r="1" />
              <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6" />
            </svg>
          </Link>
        )}

        {/* ACCOUNT ICON FAR RIGHT */}
        <div
          ref={dropdownRef}
          className="relative inline-flex items-center py-1"
          onMouseEnter={() => setIsDropdownOpen(true)}
          onMouseLeave={() => setIsDropdownOpen(false)}
        >
          <button
            type="button"
            aria-label="Account"
            title="Account"
            onClick={(e) => {
              e.stopPropagation();
              setIsDropdownOpen(true); // Keep a click open after mouse-enter has already opened the menu.
            }}
            className={iconBtnClass}
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.1"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="w-[22px] h-[22px]"
            >
              <circle cx="12" cy="8" r="4" />
              <path d="M20 21a8 8 0 1 0-16 0" />
            </svg>
          </button>

          {isDropdownOpen && (
            <div className="absolute right-0 top-full pt-1.5 z-50">
              <div className="bg-[var(--surface)] border border-[var(--border-strong)] rounded-xl min-w-[210px] p-3 shadow-[0_10px_25px_rgba(0,0,0,0.12)]">
                <div className="text-[13px] font-extrabold text-[var(--brand-ink)] px-1.5 py-1">
                  {account
                    ? isSeller
                      ? `${account.name} (Seller • Store #${account.store_id})`
                      : `${account.name} (#${account.customer_id})`
                    : "Guest"}
                </div>

                {account?.role === "customer" && <p className="px-1.5 text-xs font-bold" data-testid="wallet-balance">Wallet: {formatMoney(account.wallet_balance_vnd)}</p>}
                <hr className="border-t border-[var(--border)] my-2" />

                {isSeller ? (
                  <Link
                    to="/seller"
                    onClick={() => setIsDropdownOpen(false)}
                    className="block w-full text-left px-1.5 py-1.5 rounded-lg text-[13px] font-bold text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)] transition"
                  >
                    Seller Dashboard
                  </Link>
                ) : (
                  <>
                    <Link
                      to="/orders"
                      onClick={() => setIsDropdownOpen(false)}
                      className="block w-full text-left px-1.5 py-1.5 rounded-lg text-[13px] font-bold text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)] transition"
                    >
                      My Orders
                    </Link>

                    <Link
                      to="/complaints"
                      onClick={() => setIsDropdownOpen(false)}
                      className="block w-full text-left px-1.5 py-1.5 rounded-lg text-[13px] font-bold text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)] transition"
                    >
                      Complaints &amp; Refunds
                    </Link>

                    <button
                      type="button"
                      onClick={() => {
                        setIsDropdownOpen(false);
                        openAddressModal();
                      }}
                      className="block w-full text-left px-1.5 py-1.5 rounded-lg text-[13px] font-bold text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)] transition bg-transparent border-none cursor-pointer"
                    >
                      My Addresses
                    </button>
                  </>
                )}

                {account && <Link to="/settings" onClick={(): void => setIsDropdownOpen(false)} className="block w-full text-left px-1.5 py-1.5 rounded-lg text-[13px] font-bold text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)] transition">Settings</Link>}

                <hr className="border-t border-[var(--border)] my-2" />

                {!account ? (
                  <button
                    type="button"
                    onClick={() => {
                      setIsDropdownOpen(false);
                      openAuthModal();
                    }}
                    className="w-full bg-[var(--accent-button)] text-white border-none rounded-lg py-2 px-3 text-[13px] font-bold cursor-pointer hover:opacity-95 transition"
                  >
                    Log in / Register
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setIsDropdownOpen(false);
                      void logout(); // Discard credentials immediately even if the backend is unreachable.
                      navigate("/");
                    }}
                    className="w-full bg-[var(--surface-muted)] text-[var(--brand-ink)] border-none rounded-lg py-2 px-3 text-[13px] font-bold cursor-pointer hover:bg-[var(--surface-muted)] transition"
                  >
                    Log Out
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
