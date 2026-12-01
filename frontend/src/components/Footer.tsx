import { Link } from "react-router-dom";

export function Footer() {
  return (
    <footer className="mt-28 bg-[var(--surface-muted)] text-[var(--brand-ink)] px-6 md:px-12 pt-10 pb-6 border-t border-[var(--border-strong)]">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6 pb-6 border-b border-[var(--border-strong)]">
        <div>
          <h3 className="text-[var(--accent)] text-lg font-extrabold tracking-wide mb-1.5">
            COMMON DAYS
          </h3>
          <p className="text-[13px] text-[var(--brand-ink)]">
            Elevated everyday essentials designed for effortless daily wear.
          </p>
        </div>

        <div className="flex flex-wrap gap-7">
          <Link to="/" className="text-sm font-bold text-[var(--brand-ink)] hover:text-[var(--accent)] transition-colors">
            Home
          </Link>
          <Link to="/products" className="text-sm font-bold text-[var(--brand-ink)] hover:text-[var(--accent)] transition-colors">
            Products
          </Link>
          <Link to="/cart" className="text-sm font-bold text-[var(--brand-ink)] hover:text-[var(--accent)] transition-colors">
            Cart
          </Link>
          <Link to="/orders" className="text-sm font-bold text-[var(--brand-ink)] hover:text-[var(--accent)] transition-colors">
            My Orders
          </Link>
        </div>
      </div>

      <div className="pt-4 text-center text-xs text-[var(--muted)]">
        © 2026 Common Days. All rights reserved.
      </div>
    </footer>
  );
}
