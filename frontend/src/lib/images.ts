import type { Category, Product, ItemRecord } from "../types"; // Keep wire records separate from presentation fields.

export const CATEGORY_IMAGES: Record<Category, string> = { tee: "/images/cotton-tee.png", shirt: "/images/linen-shirt.png", polo: "/images/polo-shirt.png", skirt: "/images/pleated-skirt.png", short: "/images/denim-shorts.png", tote: "/images/canvas-tote.png" }; // Preserve existing assets.

export function imageFor(category: Category | null): string { // Give unknown prefixes a real generic asset.
  return category ? CATEGORY_IMAGES[category] : "/images/Logo.png"; // Avoid inventing a category.
} // End fallback selection.

export function productView(item: ItemRecord): Product { // Add a presentation-only fallback without changing the stored URL.
  return { ...item, img: item.image_url || imageFor(item.cat) }; // Keep image_url intact for later edits.
} // End view adaptation.
