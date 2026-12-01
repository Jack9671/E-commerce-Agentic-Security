import type { Category } from "../types"; // Retain only static presentation metadata.
export const SHIPPING_FEE_VND = "30000.00"; // Preview the fixed fee; the backend calculates the saved total.
export const HOME_CATEGORIES: { label: string; cat: Category; img: string }[] = [ // Keep homepage links and assets without mock products.
  { label: "Tee", cat: "tee", img: "/images/cotton-tee.png" }, // Preserve the tee link.
  { label: "Shirt", cat: "shirt", img: "/images/linen-shirt.png" }, // Preserve the shirt link.
  { label: "Polo", cat: "polo", img: "/images/polo-shirt.png" }, // Preserve the polo link.
  { label: "Skirt", cat: "skirt", img: "/images/pleated-skirt.png" }, // Preserve the skirt link.
  { label: "Tote", cat: "tote", img: "/images/canvas-tote.png" }, // Preserve the tote link.
]; // Keep all catalog records on the backend.
