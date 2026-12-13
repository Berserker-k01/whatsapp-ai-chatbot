import { Literata } from "next/font/google";

/** Display face of the public pages (landing, sign-in, sign-up); the app keeps Inter. Covers Latin and Cyrillic. */
export const serif = Literata({
  variable: "--font-serif",
  subsets: ["latin", "latin-ext", "cyrillic"],
  style: ["normal", "italic"],
});
