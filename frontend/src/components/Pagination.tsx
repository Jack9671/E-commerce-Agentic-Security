import { useEffect, useState, type FormEvent } from "react";

export type PaginationVariant = "ellipsis" | "compact";

interface PaginationProps {
  currentPage: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  variant?: PaginationVariant;
}

// Compute compact page list with ellipsis (e.g. 1 2 3 ... 13 or 1 ... 6 7 8 ... 13)
function getVisiblePages(currentPage: number, totalPages: number): (number | "...")[] {
  if (totalPages <= 5) {
    return Array.from({ length: totalPages }, (_, i) => i + 1);
  }
  if (currentPage <= 2) {
    return [1, 2, 3, "...", totalPages];
  }
  if (currentPage === 3) {
    return [1, 2, 3, 4, "...", totalPages];
  }
  if (currentPage >= totalPages - 1) {
    return [1, "...", totalPages - 2, totalPages - 1, totalPages];
  }
  if (currentPage === totalPages - 2) {
    return [1, "...", totalPages - 3, totalPages - 2, totalPages - 1, totalPages];
  }
  return [1, "...", currentPage - 1, currentPage, currentPage + 1, "...", totalPages];
}
{/* Pagination variants: "ellipsis" (Prev 1 2 3 ... 13 Next) | "compact" (Prev [ 2 ] / 13 Next). */}
{/* NOTE: If you change the `variant` prop here, remember to keep `src/components/Pagination.tsx` in sync. */}
export function Pagination({
  currentPage,
  totalPages,
  onPageChange,
  variant = "ellipsis",
}: PaginationProps) {
  const [pageInput, setPageInput] = useState(String(currentPage));

  useEffect(() => {
    setPageInput(String(currentPage));
  }, [currentPage]);

  if (totalPages <= 1) return null;

  const isFirstPage = currentPage <= 1;
  const isLastPage = currentPage >= totalPages;

  const goToPage = (page: number) => {
    const clamped = Math.max(1, Math.min(totalPages, page));
    if (clamped !== currentPage) {
      onPageChange(clamped);
    }
    setPageInput(String(clamped));
  };

  const handleJumpSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsed = parseInt(pageInput, 10);
    if (Number.isNaN(parsed)) {
      setPageInput(String(currentPage));
      return;
    }
    goToPage(parsed);
  };

  const navBtnClass = (disabled: boolean) =>
    `h-10 px-4 rounded-xl border text-sm font-extrabold transition ${
      disabled
        ? "bg-[var(--surface)] border-[var(--border)] text-[var(--border-strong)] cursor-not-allowed"
        : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] cursor-pointer hover:border-[var(--accent)] hover:text-[var(--accent)]"
    }`;

  return (
    <nav
      aria-label="Product pagination"
      className="flex flex-wrap items-center justify-center gap-2 mt-10"
    >
      {/* Prev button (locked on page 1) */}
      <button
        type="button"
        disabled={isFirstPage}
        onClick={() => goToPage(currentPage - 1)}
        className={navBtnClass(isFirstPage)}
      >
        Prev
      </button>

      {variant === "ellipsis" ? (
        /* STYLE 1: Smart Ellipsis (Prev 1 2 3 ... 13 Next) */
        getVisiblePages(currentPage, totalPages).map((item, idx) =>
          item === "..." ? (
            <span
              key={`ellipsis-${idx}`}
              className="w-8 h-10 inline-flex items-center justify-center text-sm font-extrabold text-[var(--muted)] select-none"
            >
              &hellip;
            </span>
          ) : (
            <button
              key={item}
              type="button"
              onClick={() => goToPage(item)}
              aria-current={item === currentPage ? "page" : undefined}
              className={`min-w-10 h-10 px-3 rounded-xl border text-sm font-extrabold transition cursor-pointer ${
                item === currentPage
                  ? "bg-[var(--accent-button)] border-[var(--accent)] text-white"
                  : "bg-[var(--surface)] border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
              }`}
            >
              {item}
            </button>
          )
        )
      ) : (
        /* STYLE 2: Compact Jump Box (Prev [ 2 ] / 13 Next) */
        <form
          onSubmit={handleJumpSubmit}
          className="inline-flex items-center gap-2 mx-1"
        >
          <input
            type="text"
            inputMode="numeric"
            value={pageInput}
            onChange={(e) => setPageInput(e.target.value.replace(/\D/g, ""))}
            onBlur={handleJumpSubmit}
            aria-label="Go to page"
            className="w-12 h-10 text-center rounded-xl border border-[var(--border-strong)] bg-[var(--surface)] text-sm font-extrabold text-[var(--accent)] outline-none focus:border-[var(--accent)]"
          />
          <span className="text-sm font-extrabold text-[var(--brand-ink)] select-none">
            / {totalPages}
          </span>
        </form>
      )}

      {/* Next button (locked on last page) */}
      <button
        type="button"
        disabled={isLastPage}
        onClick={() => goToPage(currentPage + 1)}
        className={navBtnClass(isLastPage)}
      >
        Next
      </button>
    </nav>
  );
}