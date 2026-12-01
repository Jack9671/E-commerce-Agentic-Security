export type Money = string; // Keep the API's exact decimal representation.

export function hundredths(value: Money): bigint { // Convert decimal strings without binary floating-point arithmetic.
  const [whole, fraction = ""] = value.split("."); // Separate whole dong and fractional hundredths.
  return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0")); // Database money is nonnegative and has at most two fractional digits.
} // End exact parsing.

export function decimal(value: bigint): Money { // Serialize integer hundredths for display and preview calculations.
  return `${value / 100n}.${(value % 100n).toString().padStart(2, "0")}`; // Preserve two fractional digits.
} // End exact formatting.

export function formatMoney(value: Money | null | undefined): string { // Format money without losing large integer precision.
  if (value == null) return "Unavailable"; // Keep unavailable legacy wallets distinct from zero.
  const amount: bigint = hundredths(value); // Parse once.
  const whole: string = new Intl.NumberFormat("vi-VN").format(amount / 100n); // Format integer dong exactly.
  const fraction: bigint = amount % 100n; // Preserve nonzero fractional values.
  return `${whole}${fraction ? `,${fraction.toString().padStart(2, "0")}` : ""} VND`; // Use one currency label throughout the UI.
} // End display formatting.

export function orderPreview(price: Money, quantity: number): Money { // Show an estimate before the backend confirms the stored total.
  return decimal(hundredths(price) * BigInt(quantity) + 3000000n); // Add one 30,000 VND shipping fee.
} // End preview calculation.

export function compareMoney(left: Money, right: Money): number { // Sort exact decimal values.
  const difference: bigint = hundredths(left) - hundredths(right); // Avoid converting amounts to Number.
  return difference < 0n ? -1 : difference > 0n ? 1 : 0; // Return a conventional comparison result.
} // End monetary comparison.
