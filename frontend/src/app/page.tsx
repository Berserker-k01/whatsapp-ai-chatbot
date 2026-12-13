import type { Metadata } from "next";
import { LandingPage } from "@/components/landing/landing-page";
import { serif } from "@/lib/fonts";

export const metadata: Metadata = {
  title: "Wasell: your customers write on WhatsApp, Wasell answers them",
  description:
    "An AI assistant that answers your WhatsApp customers with your real prices and stock, sends invoices and hands over to your team. Billing, inventory and reports included.",
};

export default function Home() {
  return (
    <div className={serif.variable}>
      <LandingPage />
    </div>
  );
}
