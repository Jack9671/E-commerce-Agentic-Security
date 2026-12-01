import { useState } from "react";
import { Link } from "react-router-dom";
import { useStore } from "../context/StoreContext";
import { formatMoney, decimal, hundredths, orderPreview } from "../lib/money"; // Keep previews exact.
import { SHIPPING_FEE_VND } from "../data/products";
import { CheckoutModal } from "../components/CheckoutModal";

export function CartPage() {
  const {
    account,
    authLoading,
    dataLoading,
    cartItem,
    updateCartQuantity,
    addresses,
    openAddressModal,
    openAuthModal,
  } = useStore();
  const [isCheckoutOpen, setIsCheckoutOpen] = useState(false);

  if (!cartItem) return <main className="min-h-[65vh] p-12 text-center text-[var(--brand-ink)]"><h1 className="mb-5 text-3xl font-extrabold">Shopping cart</h1><p>Your cart is empty.</p><Link className="mt-5 inline-block font-bold text-[var(--accent)]" to="/products">SHOP NOW</Link></main>; // Start without a fake product.
  const itemsTotal = decimal(hundredths(cartItem.unit_price_vnd) * BigInt(cartItem.quantity)); // Calculate a preview using integer hundredths.
  const orderTotal = orderPreview(cartItem.unit_price_vnd, cartItem.quantity); // The backend confirms the saved total.
  const storeName = cartItem.store_name; // Display the actual catalog store name.

  return (
    <main className="bg-[var(--surface)] px-6 md:px-16 pt-12 pb-24 min-h-[75vh]">
      <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
        <h1 className="text-[var(--accent)] text-[38px] font-extrabold">
          Shopping cart
        </h1>
        <button
          type="button"
          onClick={openAddressModal}
          className="bg-[var(--canvas)] text-[var(--brand-ink)] border border-[var(--border-strong)] rounded-full px-5 py-2 text-sm font-extrabold cursor-pointer hover:border-[var(--accent)] hover:text-[var(--accent)] transition"
        >
          My Addresses{addresses.length > 0 ? ` (${addresses.length})` : ""}
        </button>
      </div>
      <hr className="border-t border-[var(--border-strong)] mb-10" />

      <div className="grid grid-cols-1 lg:grid-cols-[1.35fr_1fr] gap-12 lg:gap-16 items-start">
        <section>
          <article className="flex flex-col sm:flex-row gap-7 items-start pb-7">
            <div className="w-[190px] h-[210px] bg-[var(--surface-muted)] shrink-0 overflow-hidden">
              <img
                src={cartItem.img}
                alt={cartItem.name}
                className="w-full h-full object-cover block"
              />
            </div>

            <div className="flex flex-col">
              <Link
                to={`/products?store=${cartItem.store_id}`}
                className="inline-flex items-center gap-1.5 w-fit mb-2 bg-[var(--canvas)] border border-[var(--border-strong)] text-[var(--brand-ink)] hover:border-[var(--accent)] hover:text-[var(--accent)] rounded-full px-3 py-1 text-[11px] font-extrabold no-underline transition"
              >
                <span>
                  Store: {storeName} (Store #{cartItem.store_id})
                </span>
              </Link>

              <h3 className="text-[var(--accent)] text-[22px] font-extrabold mb-1">
                {cartItem.name}
              </h3>
              <p className="text-[var(--accent)] text-[30px] font-medium my-3">
                {formatMoney(cartItem.unit_price_vnd)}
              </p>

              <div className="inline-flex items-center justify-between bg-[var(--border-strong)] text-white rounded-full w-[145px] px-4 py-1 font-bold">
                <button
                  type="button"
                  onClick={() => updateCartQuantity(cartItem.quantity - 1)}
                  className="bg-transparent border-none text-white text-lg font-bold cursor-pointer"
                >
                  -
                </button>
                <span className="text-[15px]">{cartItem.quantity}</span>
                <button
                  type="button"
                  onClick={() => updateCartQuantity(cartItem.quantity + 1)}
                  className="bg-transparent border-none text-white text-lg font-bold cursor-pointer"
                >
                  +
                </button>
              </div>
            </div>
          </article>
        </section>

        <aside className="flex flex-col gap-[18px]">
          <div className="bg-[var(--surface-muted)] px-7 pt-6 pb-8 text-[var(--brand-ink)]">
            <div className="flex justify-between items-start">
              <h2 className="text-[22px] font-extrabold leading-[1.25]">
                Order
                <br />
                Summary
              </h2>
              <div className="flex flex-col items-end font-extrabold text-[15px]">
                <span className="mb-2">{cartItem.quantity}</span>
                <span>Item(s)</span>
              </div>
            </div>

            <hr className="border-t border-[var(--muted)] my-4" />

            <div className="flex justify-between text-sm font-bold text-[var(--muted)] mb-3.5">
              <span>Store</span>
              <span className="text-[var(--brand-ink)]">
                {storeName} (#{cartItem.store_id})
              </span>
            </div>

            <div className="flex justify-between text-sm font-bold text-[var(--muted)] mb-3.5">
              <span>Item&apos;s total</span>
              <span>{formatMoney(itemsTotal)}</span>
            </div>

            <div className="flex justify-between text-sm font-bold text-[var(--muted)] mb-3.5">
              <span>Shipping</span>
              <span>{formatMoney(SHIPPING_FEE_VND)}</span>
            </div>

            <hr className="border-t border-[var(--muted)] my-4" />

            <div className="flex justify-between text-lg font-extrabold text-[var(--brand-ink)] mt-2">
              <span>Order total</span>
              <span>{formatMoney(orderTotal)}</span>
            </div>
          </div>

          <button
            type="button"
            disabled={authLoading || dataLoading /* Wait for saved addresses before opening checkout. */}
            onClick={() => { if (account?.role === "customer") setIsCheckoutOpen(true); else openAuthModal(); }}
            className="mt-2 bg-[var(--border-strong)] text-white border-none rounded-full py-3.5 px-8 text-[17px] font-extrabold tracking-[0.5px] cursor-pointer transition duration-200 hover:bg-[var(--accent-button)] hover:-translate-y-0.5"
          >
            CHECK OUT
          </button>
        </aside>
      </div>

      <CheckoutModal
        isOpen={isCheckoutOpen}
        onClose={() => setIsCheckoutOpen(false)}
      />
    </main>
  );
}
