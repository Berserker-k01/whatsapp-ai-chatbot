"use client";

import { ArrowLeft, Check, CheckCheck } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { PHOTO_CREDITS, PHOTOS } from "@/components/landing/photos";
import { LanguageSelect } from "@/components/language-select";
import { Logo } from "@/components/logo";
import { usePreferences } from "@/components/providers";

// The fabric shop photo, credited as its CC BY license requires.
const PHOTO = PHOTOS.fabricShop;
const CREDIT = PHOTO_CREDITS[0];

/**
 * Sign-in and sign-up frame: the form on the left, and on large screens a photo of a real shop
 * with a glimpse of the assistant at work. Same paper, green and serif as the landing page.
 */
export function AuthShell({ children, wide = false }: { children: React.ReactNode; wide?: boolean }) {
  const { t } = usePreferences();
  return (
    <div className="grid min-h-dvh bg-[#fbf9f5] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="flex min-h-dvh flex-col px-5 py-5 sm:px-10">
        <header className="flex items-center justify-between gap-4">
          <Link href="/" aria-label="Wasell" className="rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand">
            <Logo />
          </Link>
          <LanguageSelect />
        </header>

        <main className="flex flex-1 items-center justify-center py-10">
          <div className={`w-full ${wide ? "max-w-xl" : "max-w-[400px]"} auth-in`}>{children}</div>
        </main>

        <footer className="flex flex-wrap items-center justify-between gap-3 text-xs text-muted">
          <Link href="/" className="inline-flex items-center gap-1.5 hover:text-foreground">
            <ArrowLeft className="size-3.5" aria-hidden />
            {t.auth.backToSite}
          </Link>
          <span>© Wasell</span>
        </footer>
      </div>

      <aside className="relative hidden overflow-hidden bg-[#0b3a2b] lg:block" aria-label={t.auth.asideKicker}>
        <Image src={PHOTO} alt="" fill priority sizes="55vw" placeholder="blur" className="object-cover" />
        {/* A scrim so the white text stays readable on any part of the photo. */}
        <div className="absolute inset-0 bg-linear-to-t from-[#0b3a2b] via-[#0b3a2b]/55 to-[#0b3a2b]/10" aria-hidden />

        <div className="relative flex h-full flex-col justify-between p-10 xl:p-14">
          <ChatGlimpse />

          <div className="max-w-lg text-white">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#e3a33a]">{t.auth.asideKicker}</p>
            <h2 className="mt-3 font-[family-name:var(--font-serif)] text-3xl leading-tight xl:text-4xl">{t.auth.asideTitle}</h2>
            <ul className="mt-6 space-y-2.5 text-sm text-white/85">
              {t.auth.asidePoints.map((point) => (
                <li key={point} className="flex items-center gap-2.5">
                  <span className="grid size-5 shrink-0 place-items-center rounded-full bg-white/15">
                    <Check className="size-3" aria-hidden />
                  </span>
                  {point}
                </li>
              ))}
            </ul>
            <p className="mt-8 text-[11px] text-white/55">
              {t.auth.photo}{" "}
              <a href={CREDIT.url} target="_blank" rel="noreferrer" className="underline-offset-2 hover:underline">
                {CREDIT.author}
              </a>
              , {CREDIT.license}
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}

/** Two WhatsApp-style bubbles: a customer question and the assistant's answer. Illustration only. */
function ChatGlimpse() {
  const { t } = usePreferences();
  return (
    <div className="ml-auto w-full max-w-xs space-y-2 text-sm" aria-hidden>
      <div className="auth-pop w-fit max-w-[85%] rounded-2xl rounded-tl-sm bg-white px-3.5 py-2.5 text-[#1c1b18] shadow-lg">
        {t.auth.chatCustomer}
        <span className="mt-1 block text-right text-[10px] text-[#8a857b]">10:42</span>
      </div>
      <div className="auth-pop ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-[#d9fdd3] px-3.5 py-2.5 text-[#1c1b18] shadow-lg [animation-delay:600ms]">
        <span className="mb-0.5 block text-[11px] font-semibold text-[#0f4a37]">{t.auth.assistant}</span>
        {t.auth.chatReply}
        <span className="mt-1 flex items-center justify-end gap-1 text-[10px] text-[#8a857b]">
          10:42
          <CheckCheck className="size-3.5 text-[#34b7f1]" />
        </span>
      </div>
    </div>
  );
}
