import { useEffect, useState } from "react";
import type { Product } from "../types";
import { useStore } from "../context/StoreContext";

import { formatMoney } from "../lib/money"; // Display exact backend prices.

interface ProductDetailModalProps {
  product: Product | null;
  onClose: () => void;
}

export function ProductDetailModal({ product, onClose }: ProductDetailModalProps) {
  const { selectCartItem } = useStore();
  const [quantity, setQuantity] = useState(1);

  useEffect(() => {
    if (product) {
      setQuantity(1);
    }
  }, [product]);

  if (!product) return null;

  const handleAddToCart = () => {
    if (quantity > product.stock_quantity) return; // Stock is rechecked again during checkout.
    selectCartItem({
      item_id: product.item_id,
      store_id: product.store_id,
      name: product.name,
      store_name: product.store_name || "",
      quantity,
      unit_price_vnd: product.current_price_vnd,
      img: product.img,
    });
    alert(`Added ${quantity} x ${product.name} to your cart!`);
    onClose();
  };

  return (
    <div
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 bg-black/55 z-[2000] flex items-center justify-center p-5"
    >
      <div className="bg-[var(--canvas)] rounded-[20px] relative shadow-[0_20px_50px_rgba(0,0,0,0.25)] animate-pop-in w-[92vw] max-h-[88vh] max-w-[1200px] p-6 md:p-10 overflow-y-auto flex items-center">
        <button
          type="button"
          onClick={onClose}
          className="absolute top-3.5 right-4 bg-transparent border-none text-[28px] leading-none text-[var(--brand-ink)] cursor-pointer hover:text-[var(--accent)]"
          aria-label="Close product modal"
        >
          &times;
        </button>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 md:gap-12 w-full items-center">
          <div className="bg-[var(--surface-muted)] rounded-2xl overflow-hidden max-h-[74vh]">
            <img
              src={product.img}
              alt={product.name}
              className="w-full h-full object-cover block"
            />
          </div>

          <div>
            <span className="text-xs font-extrabold text-[var(--info)] tracking-wider">
              STORE #{product.store_id} • ITEM #{product.item_id}
            </span>
            <h2 className="text-2xl md:text-[34px] font-extrabold text-[var(--accent)] my-2">
              {product.name}
            </h2>
            <p className="text-xl md:text-[26px] font-bold text-[var(--brand-ink)] mb-4">
              {formatMoney(product.current_price_vnd)}
            </p>
            <p className="text-sm leading-relaxed text-[var(--muted)] mb-6">
              Crafted for everyday comfort with breathable fabric and a relaxed silhouette.
              Designed to pair effortlessly with your daily wardrobe essentials.
            </p>

            <div className="mb-5">
              <label className="block text-[13px] font-extrabold text-[var(--brand-ink)] mb-2">
                Quantity
              </label>
              <div className="inline-flex items-center justify-between bg-[var(--border-strong)] text-white rounded-full w-[145px] px-4 py-1 font-bold">
                <button
                  type="button"
                  onClick={() => setQuantity((q) => (q > 1 ? q - 1 : 1))}
                  className="bg-transparent border-none text-white text-lg font-bold cursor-pointer"
                >
                  -
                </button>
                <span className="text-[15px]">{quantity}</span>
                <button
                  type="button"
                  onClick={() => setQuantity((q) => Math.min(product.stock_quantity, q + 1))}
                  className="bg-transparent border-none text-white text-lg font-bold cursor-pointer"
                >
                  +
                </button>
              </div>
            </div>

            <div>
              <button
                type="button"
                onClick={handleAddToCart}
              disabled={product.stock_quantity < quantity}
                className="mt-3 bg-[var(--accent-button)] text-white border-none rounded-full px-10 py-3.5 text-[15px] font-extrabold cursor-pointer hover:opacity-95 transition"
              >
                ADD TO CART
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
