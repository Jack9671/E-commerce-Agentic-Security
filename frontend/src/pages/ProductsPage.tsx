import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { catalogApi } from "../lib/api"; // Load real catalog pages and store search.
import { formatMoney } from "../lib/money"; // Display exact backend money.
import { useAction } from "../hooks/useAction"; // Show live item-detail failures.
import { ActionNotice } from "../components/ActionNotice"; // Preserve the catalog while loading details.
import type { Category, Gender, PriceRange, Product } from "../types";
import { ProductDetailModal } from "../components/ProductDetailModal";
import { Pagination } from "../components/Pagination";

const ITEMS_PER_PAGE = 8;

const GENDER_OPTIONS: { value: Gender; label: string }[] = [
  { value: "women", label: "Women" },
  { value: "men", label: "Men" },
];

const CATEGORY_OPTIONS: { value: Category; label: string }[] = [
  { value: "tee", label: "Tee" },
  { value: "shirt", label: "Shirt" },
  { value: "polo", label: "Polo" },
  { value: "skirt", label: "Skirt" },
  { value: "short", label: "Short" },
  { value: "tote", label: "Tote" },
];

const PRICE_OPTIONS: { value: PriceRange; label: string }[] = [
  { value: "all", label: "All Prices" },
  { value: "under250", label: "Under 250,000đ" },
  { value: "250to350", label: "250,000đ - 350,000đ" },
  { value: "over350", label: "Over 350,000đ" },
];

interface StoreOption {
  store_id: number;
  name: string;
  itemCount: number;
}

export function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams(); // Preserve existing storefront URLs.
  const gridRef = useRef<HTMLDivElement>(null); // Keep pagination scrolling.
  const [selectedGenders, setSelectedGenders] = useState<Gender[]>([]); // Send selected filters to the backend.
  const [selectedCats, setSelectedCats] = useState<Category[]>([]); // Preserve the category sidebar.
  const [selectedPrice, setSelectedPrice] = useState<PriceRange>("all"); // Translate exclusive price bands precisely.
  const [currentPage, setCurrentPage] = useState(1); // Use server pagination.
  const [activeProduct, setActiveProduct] = useState<Product | null>(null); // Open only fresh item details.
  const [storeQuery, setStoreQuery] = useState(""); // Search actual store names.
  const [showStoreDropdown, setShowStoreDropdown] = useState(false); // Preserve the existing dropdown.
  const [storeOptions, setStoreOptions] = useState<StoreOption[]>([]); // Hold the real directory.
  const [matchingStores, setMatchingStores] = useState<StoreOption[]>([]); // Hold backend search results.
  const [pageItems, setPageItems] = useState<Product[]>([]); // Never load the fixed mock dataset.
  const [total, setTotal] = useState(0); // Use backend result counts.
  const [totalPages, setTotalPages] = useState(0); // Use backend page counts.
  const [loading, setLoading] = useState(true); // Separate loading from an empty catalog.
  const [error, setError] = useState(""); // Surface catalog failures.
  const [reload, setReload] = useState(0); // Refresh public data when returning to the page.
  const detailAction = useAction(); // Prevent overlapping detail requests.
  const keyword = (searchParams.get("q") || "").trim(); // Keep the header search URL.
  const queryCat = searchParams.get("cat") as Category | null; // Read existing category deep links.
  const queryGender = searchParams.get("gender") as Gender | null; // Read existing gender deep links.
  const storeValue = Number(searchParams.get("store")); // Map the UI URL to the API's store_id filter.
  const selectedStoreId = Number.isInteger(storeValue) && storeValue > 0 ? storeValue : null; // Reject invalid local filter values.
  const selectedStore = useMemo(() => storeOptions.find((store) => store.store_id === selectedStoreId) || null, [storeOptions, selectedStoreId]); // Preserve actual store names.
  const storeNameMap = useMemo(() => new Map(storeOptions.map((store) => [store.store_id, store.name])), [storeOptions]); // Resolve badges from the real directory.
  useEffect(() => { setSelectedCats(queryCat && CATEGORY_OPTIONS.some((option) => option.value === queryCat) ? [queryCat] : []); setCurrentPage(1); }, [queryCat]); // Apply category deep links.
  useEffect(() => { setSelectedGenders(queryGender && GENDER_OPTIONS.some((option) => option.value === queryGender) ? [queryGender] : []); setCurrentPage(1); }, [queryGender]); // Apply gender deep links.
  useEffect(() => { setCurrentPage(1); }, [keyword, selectedStoreId]); // Reset paging on search changes.
  useEffect(() => { const focus = (): void => setReload((value) => value + 1); window.addEventListener("focus", focus); return (): void => window.removeEventListener("focus", focus); }, []); // Refresh after seller changes in another window.
  useEffect(() => { // Load the complete directory for selected-store badges.
    const controller = new AbortController(); // Cancel an obsolete public read.
    void catalogApi.stores("", controller.signal).then((result) => setStoreOptions(result.stores.map((store) => ({ ...store, itemCount: store.item_count })))).catch((failure: unknown) => { if (!(failure instanceof DOMException && failure.name === "AbortError")) setError(failure instanceof Error ? failure.message : "Cannot load stores."); }); // Show genuine network failures.
    return (): void => controller.abort(); // Release the directory request.
  }, [reload]); // Refresh on page focus.
  useEffect(() => { // Search stores through the public endpoint.
    const controller = new AbortController(); // Ignore results from earlier search text.
    const timer = window.setTimeout(() => { void catalogApi.stores(storeQuery, controller.signal).then((result) => setMatchingStores(result.stores.map((store) => ({ ...store, itemCount: store.item_count })))).catch((failure: unknown) => { if (!(failure instanceof DOMException && failure.name === "AbortError")) setError(failure instanceof Error ? failure.message : "Cannot search stores."); }); }, 150); // Debounce typing without inventing local records.
    return (): void => { window.clearTimeout(timer); controller.abort(); }; // Cancel stale searches.
  }, [storeQuery, reload]); // Keep dropdown results current.
  useEffect(() => { // Load only the requested server page.
    const controller = new AbortController(); // Cancel earlier filters and pages.
    setLoading(true); setError(""); // Keep failure and empty states separate.
    const minimum = selectedPrice === "250to350" ? "250000.00" : selectedPrice === "over350" ? "350000.01" : undefined; // Preserve strict greater-than filtering.
    const maximum = selectedPrice === "under250" ? "249999.99" : selectedPrice === "250to350" ? "350000.00" : undefined; // Preserve strict less-than filtering.
    void catalogApi.items({ q: keyword, store_id: selectedStoreId, gender: selectedGenders.join(","), cat: selectedCats.join(","), min_price_vnd: minimum, max_price_vnd: maximum, page: currentPage, page_size: ITEMS_PER_PAGE }, controller.signal).then((result) => { setPageItems(result.items); setTotal(result.total); setTotalPages(result.total_pages); if (result.total_pages && currentPage > result.total_pages) setCurrentPage(result.total_pages); }).catch((failure: unknown) => { if (!(failure instanceof DOMException && failure.name === "AbortError")) setError(failure instanceof Error ? failure.message : "Cannot load items."); }).finally(() => { if (!controller.signal.aborted) setLoading(false); }); // Keep stale responses out of the page.
    return (): void => controller.abort(); // Release the previous request.
  }, [keyword, selectedStoreId, selectedGenders, selectedCats, selectedPrice, currentPage, reload]); // Match every visible filter.
  const handleSelectStore = (id: number): void => { const next = new URLSearchParams(searchParams); next.set("store", String(id)); setSearchParams(next); setStoreQuery(""); setShowStoreDropdown(false); setCurrentPage(1); }; // Preserve the existing URL shape.
  const handleClearStore = (): void => { const next = new URLSearchParams(searchParams); next.delete("store"); setSearchParams(next); setCurrentPage(1); }; // Return to the full real catalog.
  const toggleGender = (gender: Gender): void => { setSelectedGenders((values) => values.includes(gender) ? values.filter((value) => value !== gender) : [...values, gender]); setCurrentPage(1); }; // Apply on the server.
  const toggleCat = (category: Category): void => { setSelectedCats((values) => values.includes(category) ? values.filter((value) => value !== category) : [...values, category]); setCurrentPage(1); }; // Apply on the server.
  const openProduct = async (id: number): Promise<void> => { const result = await detailAction.run(() => catalogApi.item(id)); if (result.ok) setActiveProduct(result.value); }; // Refresh live price and stock before opening.

  return (
    <>
      <section>
        <img
          src="/images/ProductList.png"
          alt="Collection Banner"
          className="w-full h-auto object-cover block"
        />
      </section>

      <main className="bg-[var(--surface)] grid grid-cols-1 md:grid-cols-[205px_1fr] gap-8 md:gap-12 px-6 md:px-16 pt-11 pb-24 items-start">
        <aside className="bg-[var(--surface-muted)] rounded-2xl px-4 py-[18px] h-fit md:sticky md:top-6">
          <div>
            <h3 className="text-[var(--accent)] text-[15px] font-extrabold uppercase tracking-[0.4px] mb-2.5">
              Gender
            </h3>
            {GENDER_OPTIONS.map((opt) => {
              const checked = selectedGenders.includes(opt.value);
              return (
                <label
                  key={opt.value}
                  className={`flex items-center gap-2.5 px-2 py-1.5 mb-1 rounded-lg font-bold text-[13px] cursor-pointer transition duration-150 ${
                    checked
                      ? "bg-[var(--accent-button)] text-white"
                      : "text-[var(--brand-ink)] hover:bg-[var(--accent-button)]/10 hover:text-[var(--accent)] hover:translate-x-[3px]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleGender(opt.value)}
                    className="accent-[#A62626] w-3.5 h-3.5 cursor-pointer"
                  />
                  <span>{opt.label}</span>
                </label>
              );
            })}
          </div>

          <hr className="border-t border-[var(--border-strong)] my-3.5" />

          <div>
            <h3 className="text-[var(--accent)] text-[15px] font-extrabold uppercase tracking-[0.4px] mb-2.5">
              Category
            </h3>
            {CATEGORY_OPTIONS.map((opt) => {
              const checked = selectedCats.includes(opt.value);
              return (
                <label
                  key={opt.value}
                  className={`flex items-center gap-2.5 px-2 py-1.5 mb-1 rounded-lg font-bold text-[13px] cursor-pointer transition duration-150 ${
                    checked
                      ? "bg-[var(--accent-button)] text-white"
                      : "text-[var(--brand-ink)] hover:bg-[var(--accent-button)]/10 hover:text-[var(--accent)] hover:translate-x-[3px]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleCat(opt.value)}
                    className="accent-[#A62626] w-3.5 h-3.5 cursor-pointer"
                  />
                  <span>{opt.label}</span>
                </label>
              );
            })}
          </div>

          <hr className="border-t border-[var(--border-strong)] my-3.5" />

          <div>
            <h3 className="text-[var(--accent)] text-[15px] font-extrabold uppercase tracking-[0.4px] mb-2.5">
              Price Range
            </h3>
            {PRICE_OPTIONS.map((opt) => {
              const checked = selectedPrice === opt.value;
              return (
                <label
                  key={opt.value}
                  className={`flex items-center gap-2.5 px-2 py-1.5 mb-1 rounded-lg font-bold text-[13px] cursor-pointer transition duration-150 ${
                    checked
                      ? "bg-[var(--accent-button)] text-white"
                      : "text-[var(--brand-ink)] hover:bg-[var(--accent-button)]/10 hover:text-[var(--accent)] hover:translate-x-[3px]"
                  }`}
                >
                  <input
                    type="radio"
                    name="priceRange"
                    checked={checked}
                    onChange={() => {
                      setSelectedPrice(opt.value);
                      setCurrentPage(1);
                    }}
                    className="accent-[#A62626] w-3.5 h-3.5 cursor-pointer"
                  />
                  <span>{opt.label}</span>
                </label>
              );
            })}
          </div>
        </aside>

        <section>
          <ActionNotice busy={detailAction.busy} error={detailAction.error || error} />
          {loading && <p role="status" className="mb-4 text-sm">Loading catalog...</p>}
          {/* Feature #6: Search Store by Name */}
          <div className="mb-7 bg-[var(--canvas)] border border-[var(--border-strong)] rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="relative flex-1 min-w-[240px] max-w-md">
              <label className="block text-[11px] font-extrabold text-[var(--brand-ink)] uppercase tracking-[0.4px] mb-1.5">
                Search Store by Name
              </label>
              <input
                type="text"
                value={storeQuery}
                onFocus={() => setShowStoreDropdown(true)}
                onBlur={() => setTimeout(() => setShowStoreDropdown(false), 150)}
                onChange={(e) => {
                  setStoreQuery(e.target.value);
                  setShowStoreDropdown(true);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && matchingStores.length > 0) {
                    e.preventDefault();
                    handleSelectStore(matchingStores[0].store_id);
                  }
                }}
                placeholder="Type store name (e.g. Shop 14, Shop 1)..."
                className="w-full px-4 py-2 border border-[var(--border-strong)] rounded-full bg-[var(--surface)] text-sm text-[var(--ink)] outline-none focus:border-[var(--accent)]"
              />

              {showStoreDropdown && (
                <div className="absolute left-0 right-0 top-full mt-1.5 bg-[var(--surface)] border border-[var(--border-strong)] rounded-xl shadow-lg max-h-64 overflow-y-auto z-30">
                  {matchingStores.length === 0 ? (
                    <p className="px-4 py-3 text-xs font-bold text-[var(--muted)]">
                      No store found matching &ldquo;{storeQuery}&rdquo;.
                    </p>
                  ) : (
                    matchingStores.map((st) => {
                      const isActive = selectedStoreId === st.store_id;
                      return (
                        <button
                          key={st.store_id}
                          type="button"
                          onMouseDown={() => handleSelectStore(st.store_id)}
                          className={`w-full text-left px-4 py-2.5 text-sm font-bold flex justify-between items-center cursor-pointer border-b border-[var(--surface-soft)] last:border-none transition ${
                            isActive
                              ? "bg-[#FEE2E2] text-[var(--accent)]"
                              : "text-[var(--brand-ink)] hover:bg-[var(--canvas)] hover:text-[var(--accent)]"
                          }`}
                        >
                          <span>
                            {st.name}{" "}
                            <span className="text-xs font-semibold text-[var(--muted)]">
                              (Store #{st.store_id})
                            </span>
                          </span>
                          <span className="text-xs font-extrabold text-[var(--brand-ink)]">
                            {st.itemCount} item{st.itemCount === 1 ? "" : "s"}
                          </span>
                        </button>
                      );
                    })
                  )}
                </div>
              )}
            </div>

            {selectedStore ? (
              <div className="flex flex-wrap items-center gap-3 bg-[#FEE2E2] text-[var(--accent)] px-4 py-2 rounded-full">
                <span className="text-xs font-extrabold">
                  Showing items from: {selectedStore.name} (Store #
                  {selectedStore.store_id})
                </span>
                <button
                  type="button"
                  onClick={handleClearStore}
                  className="bg-[var(--accent-button)] text-white border-none rounded-full px-3 py-1 text-[11px] font-extrabold cursor-pointer hover:opacity-90"
                >
                  Show All Stores
                </button>
              </div>
            ) : (
              <span className="text-xs font-bold text-[var(--muted)]">
                Showing {total} item
                {total === 1 ? "" : "s"} across all stores
              </span>
            )}
          </div>

          <div
            ref={gridRef}
            className="grid grid-cols-1 sm:grid-cols-2 gap-x-12 gap-y-10"
          >
            {!loading && !error && pageItems.length === 0 ? (
              <p className="text-[var(--muted)] font-bold">
                No matching products found.
              </p>
            ) : (
              pageItems.map((product) => {
                const storeName =
                  product.store_name || storeNameMap.get(product.store_id) || "";

                return (
                  <article
                    key={product.item_id}
                    role="button"
                    tabIndex={0}
                    aria-label={`View ${product.name}`}
                    onKeyDown={(event) => { if (event.key === "Enter") void openProduct(product.item_id); }}
                    onClick={() => { void openProduct(product.item_id); }}
                    className="group cursor-pointer transition-transform duration-200 hover:-translate-y-1.5"
                  >
                    <div className="bg-[var(--surface-muted)] aspect-[1/1.05] overflow-hidden mb-2.5">
                      <img
                        src={product.img}
                        alt={product.name}
                        className="w-full h-full object-cover block"
                      />
                    </div>
                    <div className="flex justify-between items-center gap-2">
                      <h4 className="text-[15px] font-bold text-[var(--ink)] transition-colors duration-200 group-hover:text-[var(--accent)]">
                        {product.name}
                      </h4>
                      <span className="text-sm font-bold text-[var(--brand-ink)] shrink-0">
                        {formatMoney(product.current_price_vnd)}
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleSelectStore(product.store_id);
                      }}
                      className="mt-1 bg-transparent border-none p-0 text-[12px] font-extrabold text-[var(--muted)] hover:text-[var(--accent)] cursor-pointer transition"
                      title={`View all items from ${storeName}`}
                    >
                      {storeName} • Store #{product.store_id}
                    </button>
                  </article>
                );
              })
            )}
          </div>

          <Pagination
            currentPage={currentPage}
            totalPages={totalPages}
            onPageChange={(page) => {
              setCurrentPage(page);
              gridRef.current?.scrollIntoView({ behavior: "smooth" });
            }}
            variant="ellipsis"
          />
        </section>
      </main>

      <ProductDetailModal
        product={activeProduct}
        onClose={() => setActiveProduct(null)}
      />
    </>
  );
}