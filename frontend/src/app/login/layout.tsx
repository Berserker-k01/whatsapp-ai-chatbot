import type { Metadata } from "next";
import { serif } from "@/lib/fonts";

export const metadata: Metadata = { title: "Sign in · Wasell" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <div className={serif.variable}>{children}</div>;
}
