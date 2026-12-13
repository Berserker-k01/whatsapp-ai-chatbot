/**
 * Exchange rates for display only. Amounts are stored and invoiced in the
 * business currency; overview screens convert them into the currency picked
 * in the top bar, marked "≈". Rates come from the API (cached there, refreshed
 * daily) and are fetched once per page load here.
 */
import { api } from "@/lib/api";

export type FxRates = {
  base: string;
  rates: Record<string, number>;
  updated_at: string | null;
  source: string;
  source_url: string;
};

let pending: Promise<FxRates | null> | null = null;

export function loadRates(): Promise<FxRates | null> {
  if (!pending) {
    pending = api<FxRates | null>("/fx/rates").catch(() => {
      pending = null; // try again on the next screen
      return null;
    });
  }
  return pending;
}

/** amount in `from` -> amount in `to`, or null when a rate is missing. */
export function convertAmount(amount: number, from: string, to: string, fx: FxRates | null): number | null {
  if (from === to) return amount;
  const a = fx?.rates[from];
  const b = fx?.rates[to];
  if (!a || !b) return null;
  return (amount / a) * b;
}
