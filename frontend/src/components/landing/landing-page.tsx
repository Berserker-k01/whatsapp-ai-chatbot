"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ArrowRight, Bot, Check, CheckCheck, FileText, Plus, QrCode, Smartphone, UserRound } from "lucide-react";
import { usePreferences } from "@/components/providers";
import { LanguageSelect } from "@/components/language-select";
import { Logo } from "@/components/logo";
import { PhoneChat } from "@/components/landing/phone-chat";
import { PHOTO_CREDITS, PHOTOS, SECTOR_PHOTOS } from "@/components/landing/photos";
import { Reveal } from "@/components/landing/reveal";
import { tokenStore } from "@/lib/api";
import { LANDING, type LandingDict } from "@/lib/i18n/landing";

type Props = { L: LandingDict };

const noop = () => () => {};

function subscribeToken(onChange: () => void) {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

/** The public home page: what Wasell does, in the visitor's language (browser language unless one was picked). */
export function LandingPage() {
  const { locale, t } = usePreferences();
  const L = LANDING[locale];
  const signedIn = useSyncExternalStore(subscribeToken, () => Boolean(tokenStore.get()), () => false);
  // The page is prerendered in English; it stays hidden for the instant it takes to switch to the visitor's language.
  const hydrated = useSyncExternalStore(noop, () => true, () => false);

  return (
    <div className={`lp-root min-h-screen bg-[var(--lp-paper)] text-[var(--lp-ink)] transition-opacity duration-300 ${hydrated ? "opacity-100" : "opacity-0"}`}>
      <noscript>
        <style>{".lp-root{opacity:1!important}"}</style>
      </noscript>
      <NavBar L={L} signedIn={signedIn} />
      <main>
        <Hero L={L} signedIn={signedIn} totalLabel={t.com.total} />
        <Sectors L={L} />
        <Product L={L} />
        <Steps L={L} />
        <Numbers L={L} />
        <World L={L} />
        <Pricing L={L} />
        <Faq L={L} />
        <FinalCta L={L} signedIn={signedIn} />
      </main>
      <Footer L={L} />
    </div>
  );
}

/* ---------- Building blocks ---------- */

function ButtonLink({ href, children, variant = "dark" }: { href: string; children: React.ReactNode; variant?: "dark" | "light" }) {
  const look =
    variant === "dark"
      ? "bg-[var(--lp-green)] text-white hover:bg-[var(--lp-green-2)]"
      : "bg-[var(--lp-paper)] text-[var(--lp-ink)] hover:bg-white";
  return (
    <Link href={href} className={`group inline-flex h-12 items-center justify-center gap-2 rounded-lg px-6 text-[15px] font-semibold transition ${look}`}>
      {children}
      <ArrowRight className="size-4 transition group-hover:translate-x-0.5" aria-hidden />
    </Link>
  );
}

function Kicker({ children, light = false }: { children: React.ReactNode; light?: boolean }) {
  return (
    <p className={`flex items-center gap-3 text-sm font-medium ${light ? "text-white/70" : "text-[var(--lp-muted)]"}`}>
      <span className={`h-px w-8 ${light ? "bg-white/40" : "bg-[var(--lp-ink)]/30"}`} aria-hidden />
      {children}
    </p>
  );
}

function Title({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <h2 className={`lp-serif text-[2rem] leading-[1.12] font-medium tracking-tight text-balance sm:text-[2.6rem] ${className}`}>{children}</h2>;
}

function Points({ items }: { items: string[] }) {
  return (
    <ul className="mt-7 space-y-3">
      {items.map((p) => (
        <li key={p} className="flex items-start gap-3 text-[15px]">
          <Check className="mt-0.5 size-[18px] shrink-0 text-[var(--lp-green)]" aria-hidden />
          {p}
        </li>
      ))}
    </ul>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-[var(--lp-line)] bg-white shadow-[0_1px_2px_rgba(28,27,24,0.05),0_12px_32px_-16px_rgba(28,27,24,0.18)] ${className}`}>{children}</div>;
}

/* ---------- Sections ---------- */

function NavBar({ L, signedIn }: Props & { signedIn: boolean }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const links: [string, string][] = [
    ["#product", L.nav.product],
    ["#how", L.nav.how],
    ["#pricing", L.nav.pricing],
    ["#faq", L.nav.faq],
  ];

  return (
    <header
      className={`sticky top-0 z-50 border-b transition-colors ${
        scrolled ? "border-[var(--lp-line)] bg-[var(--lp-paper)]/95 backdrop-blur" : "border-transparent bg-[var(--lp-paper)]"
      }`}
    >
      <nav className="mx-auto flex h-16 max-w-6xl items-center gap-8 px-5 sm:px-8">
        <Link href="/" aria-label="Wasell">
          <Logo />
        </Link>
        <div className="hidden items-center gap-7 text-[15px] text-[var(--lp-muted)] lg:flex">
          {links.map(([href, label]) => (
            <a key={href} href={href} className="transition hover:text-[var(--lp-ink)]">
              {label}
            </a>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-2">
          <LanguageSelect compact />
          {signedIn ? (
            <Link href="/dashboard" className="hidden h-9 items-center rounded-lg bg-[var(--lp-green)] px-4 text-sm font-semibold text-white hover:bg-[var(--lp-green-2)] sm:inline-flex">
              {L.nav.dashboard}
            </Link>
          ) : (
            <>
              <Link href="/login" className="hidden h-9 items-center px-3 text-sm font-medium text-[var(--lp-ink)] hover:underline sm:inline-flex">
                {L.nav.login}
              </Link>
              <Link href="/register" className="inline-flex h-9 items-center rounded-lg bg-[var(--lp-green)] px-3 text-sm font-semibold whitespace-nowrap text-white sm:px-4 hover:bg-[var(--lp-green-2)]">
                {L.nav.start}
              </Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}

function Hero({ L, signedIn, totalLabel }: Props & { signedIn: boolean; totalLabel: string }) {
  return (
    <section className="mx-auto grid max-w-6xl gap-14 px-5 pt-12 pb-20 sm:px-8 lg:grid-cols-[1fr_1fr] lg:items-center lg:gap-10 lg:pt-16 lg:pb-28">
      <div className="lp-in">
        <Kicker>{L.hero.kicker}</Kicker>
        <h1 className="lp-serif mt-6 text-[2.6rem] leading-[1.05] font-medium tracking-tight text-balance sm:text-[3.6rem]">
          {L.hero.title} <em className="text-[var(--lp-green)]">{L.hero.titleEm}</em>
        </h1>
        <p className="mt-6 max-w-xl text-lg leading-relaxed text-[var(--lp-muted)]">{L.hero.subtitle}</p>
        <div className="mt-9 flex flex-wrap items-center gap-x-6 gap-y-4">
          <ButtonLink href={signedIn ? "/dashboard" : "/register"}>{signedIn ? L.nav.dashboard : L.hero.primary}</ButtonLink>
          <a href="#product" className="text-[15px] font-semibold underline decoration-[var(--lp-accent)] decoration-2 underline-offset-[6px] hover:decoration-[var(--lp-green)]">
            {L.hero.secondary}
          </a>
        </div>
        <p className="mt-7 flex items-center gap-2 text-sm text-[var(--lp-muted)]">
          <Check className="size-4 text-[var(--lp-green)]" aria-hidden />
          {L.hero.note}
        </p>
      </div>

      <div className="lp-in relative [animation-delay:120ms] lg:pl-10">
        <div className="relative ml-auto aspect-[4/5] w-full max-w-[460px] overflow-hidden rounded-[1.75rem] sm:aspect-[5/6]">
          <Image src={PHOTOS.fabricShop} alt="" fill priority placeholder="blur" sizes="(min-width: 1024px) 460px, 100vw" className="object-cover object-[60%_50%]" />
        </div>
        <div className="relative -mt-56 flex justify-start sm:-mt-72 lg:absolute lg:-bottom-10 lg:-left-6 lg:mt-0">
          <div className="origin-bottom-left sm:scale-90">
            <PhoneChat
              lines={L.chat}
              business={L.meta.business}
              online={L.meta.online}
              typing={L.meta.typing}
              placeholder={L.meta.placeholder}
              totalLabel={totalLabel}
            />
          </div>
        </div>
      </div>
    </section>
  );
}

function Sectors({ L }: Props) {
  return (
    <section className="border-y border-[var(--lp-line)] bg-[var(--lp-paper-2)] py-14">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <Reveal>
          <p className="lp-serif max-w-xl text-xl leading-snug sm:text-2xl">{L.sectors.title}</p>
        </Reveal>
        <div className="-mx-5 mt-8 flex snap-x gap-4 overflow-x-auto px-5 pb-2 sm:mx-0 sm:grid sm:grid-cols-5 sm:overflow-visible sm:px-0">
          {L.sectors.items.map((label, i) => (
            <Reveal key={label} delay={i * 70} className="w-40 shrink-0 snap-start sm:w-auto">
              <figure>
                <div className="relative aspect-[3/4] overflow-hidden rounded-xl">
                  <Image src={SECTOR_PHOTOS[i]} alt="" fill placeholder="blur" sizes="(min-width: 640px) 20vw, 160px" className="object-cover transition duration-500 hover:scale-[1.03]" />
                </div>
                <figcaption className="mt-2.5 text-sm font-medium">{label}</figcaption>
              </figure>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function Product({ L }: Props) {
  return (
    <section id="product" className="mx-auto max-w-6xl scroll-mt-20 space-y-28 px-5 py-24 sm:px-8 lg:py-32">
      <FeatureRow kicker={`01  ${L.answer.kicker}`} title={L.answer.title} text={L.answer.text} points={L.answer.points} visual={<Demo L={L} />} />
      <FeatureRow
        reverse
        kicker={`02  ${L.billing.kicker}`}
        title={L.billing.title}
        text={L.billing.text}
        points={L.billing.points}
        visual={<BillingVisual L={L} />}
      />
      <FeatureRow kicker={`03  ${L.team.kicker}`} title={L.team.title} text={L.team.text} points={L.team.points} visual={<InboxVisual L={L} />} />

      <div>
        <Reveal>
          <p className="lp-serif text-2xl">{L.more.title}</p>
        </Reveal>
        <div className="mt-6 grid gap-8 sm:grid-cols-3">
          {L.more.items.map((item, i) => (
            <Reveal key={item.title} delay={i * 80} className="border-t-2 border-[var(--lp-ink)] pt-5">
              <h3 className="font-semibold">{item.title}</h3>
              <p className="mt-2 text-[15px] leading-relaxed text-[var(--lp-muted)]">{item.text}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function FeatureRow({
  kicker,
  title,
  text,
  points,
  visual,
  reverse = false,
}: {
  kicker: string;
  title: string;
  text: string;
  points: string[];
  visual: React.ReactNode;
  reverse?: boolean;
}) {
  return (
    <div className="grid items-center gap-12 lg:grid-cols-2 lg:gap-20">
      <Reveal className={reverse ? "lg:order-2" : ""}>
        <Kicker>
          <span className="whitespace-pre tabular-nums">{kicker}</span>
        </Kicker>
        <Title className="mt-5">{title}</Title>
        <p className="mt-5 text-lg leading-relaxed text-[var(--lp-muted)]">{text}</p>
        <Points items={points} />
      </Reveal>
      <Reveal delay={120} className={reverse ? "lg:order-1" : ""}>
        {visual}
      </Reveal>
    </div>
  );
}

function Demo({ L }: Props) {
  const [picked, setPicked] = useState<number | null>(null);
  const [answered, setAnswered] = useState(false);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const ask = (i: number) => {
    window.clearTimeout(timer.current);
    setPicked(i);
    setAnswered(false);
    timer.current = window.setTimeout(() => setAnswered(true), 1000);
  };
  const chip = picked === null ? null : L.demo.chips[picked];

  return (
    <Card className="overflow-hidden">
      <div className="border-b border-[var(--lp-line)] px-5 py-4">
        <p className="text-sm text-[var(--lp-muted)]">{L.answer.prompt}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {L.demo.chips.map((c, i) => (
            <button
              key={c.q}
              type="button"
              onClick={() => ask(i)}
              aria-pressed={picked === i}
              className={`rounded-full border px-3.5 py-1.5 text-sm transition ${
                picked === i
                  ? "border-[var(--lp-green)] bg-[var(--lp-green)] text-white"
                  : "border-[var(--lp-line)] bg-[var(--lp-paper)] hover:border-[var(--lp-ink)]/40"
              }`}
            >
              {c.q}
            </button>
          ))}
        </div>
      </div>
      <div className="flex min-h-[260px] flex-col justify-end gap-2 bg-chat-bg p-5 text-gray-900" aria-live="polite">
        {chip === null ? (
          <div className="m-auto flex items-center gap-2 text-sm text-gray-500">
            <Smartphone className="size-4" aria-hidden />
            {L.meta.business}
          </div>
        ) : (
          <>
            <div key={`q${picked}`} className="lp-pop max-w-[80%] self-end rounded-xl rounded-tr-sm bg-chat-out px-3.5 py-2 text-sm shadow-sm">
              {chip.q}
            </div>
            {!answered ? (
              <div className="lp-pop flex w-14 items-center justify-center gap-1 self-start rounded-xl rounded-tl-sm bg-white px-3 py-3 shadow-sm">
                <span className="lp-dot size-1.5 rounded-full bg-gray-400" />
                <span className="lp-dot size-1.5 rounded-full bg-gray-400 [animation-delay:150ms]" />
                <span className="lp-dot size-1.5 rounded-full bg-gray-400 [animation-delay:300ms]" />
              </div>
            ) : (
              <>
                <div className="lp-pop max-w-[85%] self-start rounded-xl rounded-tl-sm bg-white px-3.5 py-2 text-sm shadow-sm">{chip.a}</div>
                {chip.handoff && (
                  <p className="lp-pop mx-auto mt-1 flex items-center gap-1.5 rounded-md bg-[#fdf1d8] px-3 py-1.5 text-xs font-medium text-[#7a4b00]">
                    <UserRound className="size-3.5" aria-hidden />
                    {L.demo.handoff}
                  </p>
                )}
                <p className="mt-2 text-center text-xs text-gray-500">{L.demo.again}</p>
              </>
            )}
          </>
        )}
      </div>
    </Card>
  );
}

function BillingVisual({ L }: Props) {
  const invoice = L.chat.find((line) => line.from === "invoice");
  return (
    <div className="relative mx-auto max-w-md">
      {invoice && invoice.from === "invoice" && (
        <Card className="p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <Logo />
              <p className="mt-3 text-sm text-[var(--lp-muted)]">{L.meta.business}</p>
            </div>
            <div className="text-right">
              <FileText className="ml-auto size-5 text-[var(--lp-muted)]" aria-hidden />
              <p className="mt-2 font-mono text-sm">{invoice.number}</p>
            </div>
          </div>
          <div className="mt-6 space-y-2 border-t border-dashed border-[var(--lp-line)] pt-4 text-sm">
            {invoice.lines.map(([label, amount]) => (
              <div key={label} className="flex justify-between gap-4">
                <span>{label}</span>
                <span className="tabular-nums">{amount}</span>
              </div>
            ))}
          </div>
          <div className="mt-4 flex items-center justify-between border-t border-[var(--lp-ink)] pt-3 font-semibold">
            <span className="flex items-center gap-1.5">
              <CheckCheck className="size-4 text-sky-500" aria-hidden />
              WhatsApp
            </span>
            <span className="tabular-nums">{invoice.total}</span>
          </div>
        </Card>
      )}
      <Card className="relative -mt-4 ml-auto w-[64%] p-4 sm:-mr-8">
        <p className="text-xs font-semibold tracking-wide text-[var(--lp-muted)] uppercase">{L.billing.stockTitle}</p>
        <ul className="mt-2 divide-y divide-[var(--lp-line)] text-sm">
          {L.billing.stock.map(([name, qty]) => (
            <li key={name} className="flex items-center justify-between gap-3 py-2">
              <span className="truncate">{name}</span>
              {qty === "0" ? (
                <span className="shrink-0 rounded bg-red-50 px-1.5 py-0.5 text-xs font-medium text-red-700">{L.billing.out}</span>
              ) : (
                <span className="shrink-0 tabular-nums">{qty}</span>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function InboxVisual({ L }: Props) {
  return (
    <Card className="mx-auto max-w-md overflow-hidden">
      <p className="border-b border-[var(--lp-line)] px-5 py-3.5 text-sm font-semibold">{L.team.inboxTitle}</p>
      <ul className="divide-y divide-[var(--lp-line)]">
        {L.team.inbox.map((row) => (
          <li key={row.name} className={`flex items-center gap-3 px-5 py-4 ${row.human ? "bg-[#fdf8ec]" : ""}`}>
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-[var(--lp-paper-2)] text-sm font-semibold">{row.name.slice(0, 1)}</span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold">{row.name}</p>
              <p className="truncate text-sm text-[var(--lp-muted)]">{row.preview}</p>
            </div>
            {row.human ? (
              <span className="flex shrink-0 items-center gap-1 rounded-md bg-[#fdf1d8] px-2 py-1 text-xs font-medium text-[#7a4b00]">
                <UserRound className="size-3.5" aria-hidden />
                {L.team.human}
              </span>
            ) : (
              <span className="flex shrink-0 items-center gap-1 rounded-md bg-[#e6f2ec] px-2 py-1 text-xs font-medium text-[var(--lp-green)]">
                <Bot className="size-3.5" aria-hidden />
                {L.team.ai}
              </span>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Steps({ L }: Props) {
  return (
    <section id="how" className="scroll-mt-20 bg-[var(--lp-paper-2)] py-24">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <Reveal>
          <Kicker>{L.steps.kicker}</Kicker>
          <Title className="mt-5 max-w-2xl">{L.steps.title}</Title>
        </Reveal>
        <ol className="mt-14 grid gap-10 md:grid-cols-3 md:gap-8">
          {L.steps.items.map((s, i) => (
            <Reveal as="li" key={s.title} delay={i * 100} className="border-t border-[var(--lp-ink)]/20 pt-6">
              <span className="lp-serif text-5xl font-medium text-[var(--lp-green)]">{i + 1}</span>
              <h3 className="mt-4 text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 leading-relaxed text-[var(--lp-muted)]">{s.text}</p>
            </Reveal>
          ))}
        </ol>
      </div>
    </section>
  );
}

function Numbers({ L }: Props) {
  const cards = [
    { data: L.numbers.shared, Icon: QrCode },
    { data: L.numbers.own, Icon: Smartphone },
  ];
  return (
    <section className="mx-auto max-w-6xl px-5 py-24 sm:px-8">
      <Reveal>
        <Kicker>{L.numbers.kicker}</Kicker>
        <Title className="mt-5 max-w-2xl">{L.numbers.title}</Title>
      </Reveal>
      <div className="mt-12 grid gap-5 md:grid-cols-2">
        {cards.map(({ data, Icon }, i) => (
          <Reveal key={data.title} delay={i * 100}>
            <Card className="h-full p-8">
              <div className="flex items-center justify-between">
                <Icon className="size-7 text-[var(--lp-green)]" strokeWidth={1.6} aria-hidden />
                <span className="rounded-md bg-[var(--lp-paper-2)] px-2.5 py-1 text-xs font-medium">{data.badge}</span>
              </div>
              <h3 className="lp-serif mt-6 text-2xl font-medium">{data.title}</h3>
              <p className="mt-2 leading-relaxed text-[var(--lp-muted)]">{data.text}</p>
              <Points items={data.points} />
            </Card>
          </Reveal>
        ))}
      </div>
    </section>
  );
}

function World({ L }: Props) {
  return (
    <section className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-24 sm:px-8 lg:grid-cols-[0.95fr_1.05fr] lg:gap-20">
      <Reveal className="relative aspect-[4/3] overflow-hidden rounded-[1.75rem]">
        <Image src={PHOTOS.customer} alt="" fill placeholder="blur" sizes="(min-width: 1024px) 520px, 100vw" className="object-cover" />
      </Reveal>
      <Reveal delay={100}>
        <Kicker>{L.world.kicker}</Kicker>
        <Title className="mt-5">{L.world.title}</Title>
        <p className="mt-5 text-lg leading-relaxed text-[var(--lp-muted)]">{L.world.text}</p>
        <div className="mt-7 flex flex-wrap gap-2">
          {L.world.chips.map((c) => (
            <span key={c} className="rounded-md border border-[var(--lp-line)] bg-white px-3 py-1.5 text-sm">
              {c}
            </span>
          ))}
        </div>
        <p className="mt-4 text-sm text-[var(--lp-muted)]">{L.world.chipsNote}</p>
      </Reveal>
    </section>
  );
}

function Pricing({ L }: Props) {
  return (
    <section id="pricing" className="scroll-mt-20 bg-[var(--lp-green)] py-24 text-white">
      <div className="mx-auto grid max-w-6xl gap-12 px-5 sm:px-8 lg:grid-cols-2 lg:gap-20">
        <Reveal>
          <Kicker light>{L.pricing.kicker}</Kicker>
          <Title className="mt-5">{L.pricing.title}</Title>
          <p className="mt-5 text-lg text-white/75">{L.pricing.subtitle}</p>
          <p className="mt-10 flex items-baseline gap-3">
            <span className="lp-serif text-6xl font-medium">{L.pricing.free}</span>
          </p>
          <p className="mt-1 text-white/75">{L.pricing.freeLabel}</p>
        </Reveal>
        <Reveal delay={100} className="lg:pt-12">
          <ul className="divide-y divide-white/15 border-y border-white/15">
            {L.pricing.points.map((p) => (
              <li key={p} className="flex items-start gap-3 py-4">
                <Check className="mt-0.5 size-[18px] shrink-0 text-[var(--lp-accent)]" aria-hidden />
                {p}
              </li>
            ))}
          </ul>
          <div className="mt-8">
            <ButtonLink href="/register" variant="light">
              {L.pricing.cta}
            </ButtonLink>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

function Faq({ L }: Props) {
  return (
    <section id="faq" className="mx-auto grid max-w-6xl scroll-mt-20 gap-10 px-5 py-24 sm:px-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-20">
      <Reveal>
        <Title>{L.faq.title}</Title>
      </Reveal>
      <div className="border-t border-[var(--lp-line)]">
        {L.faq.items.map((item) => (
          <details key={item.q} className="group border-b border-[var(--lp-line)]">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-5 text-[17px] font-medium [&::-webkit-details-marker]:hidden">
              {item.q}
              <Plus className="size-5 shrink-0 text-[var(--lp-muted)] transition duration-200 group-open:rotate-45" aria-hidden />
            </summary>
            <p className="pb-6 leading-relaxed text-[var(--lp-muted)]">{item.a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

function FinalCta({ L, signedIn }: Props & { signedIn: boolean }) {
  return (
    <section className="px-5 pb-24 sm:px-8">
      <Reveal className="relative mx-auto max-w-6xl overflow-hidden rounded-[1.75rem]">
        <Image src={PHOTOS.market} alt="" fill placeholder="blur" sizes="(min-width: 1152px) 1152px, 100vw" className="object-cover" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#10261d]/95 via-[#10261d]/80 to-[#10261d]/30" aria-hidden />
        <div className="relative max-w-xl px-8 py-16 text-white sm:px-14 sm:py-20">
          <Title>{L.cta.title}</Title>
          <p className="mt-4 text-lg text-white/80">{L.cta.text}</p>
          <div className="mt-8">
            <ButtonLink href={signedIn ? "/dashboard" : "/register"} variant="light">
              {signedIn ? L.nav.dashboard : L.cta.button}
            </ButtonLink>
          </div>
        </div>
      </Reveal>
    </section>
  );
}

function Footer({ L }: Props) {
  return (
    <footer className="border-t border-[var(--lp-line)] bg-[var(--lp-paper-2)] px-5 py-12 sm:px-8">
      <div className="mx-auto max-w-6xl">
        <div className="flex flex-col justify-between gap-8 md:flex-row md:items-start">
          <div className="max-w-xs">
            <Logo />
            <p className="mt-3 text-sm text-[var(--lp-muted)]">{L.footer.tagline}</p>
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            <a href="#product" className="hover:underline">{L.nav.product}</a>
            <a href="#pricing" className="hover:underline">{L.nav.pricing}</a>
            <a href="#faq" className="hover:underline">{L.nav.faq}</a>
            <Link href="/login" className="hover:underline">{L.nav.login}</Link>
            <Link href="/register" className="hover:underline">{L.nav.start}</Link>
          </div>
        </div>
        <p className="mt-10 text-xs leading-relaxed text-[var(--lp-muted)]">
          {L.footer.credits}:{" "}
          {PHOTO_CREDITS.map((c, i) => (
            <span key={c.url}>
              <a href={c.url} target="_blank" rel="noopener noreferrer" className="underline hover:text-[var(--lp-ink)]">
                {c.title}
              </a>{" "}
              ({c.author}, {c.license}){i < PHOTO_CREDITS.length - 1 ? " · " : ""}
            </span>
          ))}
        </p>
        <p className="mt-3 text-xs text-[var(--lp-muted)]">© Wasell. {L.footer.rights}</p>
      </div>
    </footer>
  );
}
