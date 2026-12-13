"use client";

import { useEffect, useState } from "react";
import { CheckCheck, ChevronLeft, FileText, Mic, Paperclip } from "lucide-react";
import type { ChatLine } from "@/lib/i18n/landing";

const BOT_TYPING_MS = 1300;
const PAUSE_MS = 1100;
const LOOP_PAUSE_MS = 4500;

/** A phone showing a customer chatting with a business; the conversation plays itself in a loop. */
export function PhoneChat({
  lines,
  business,
  online,
  typing,
  placeholder,
  totalLabel,
}: {
  lines: ChatLine[];
  business: string;
  online: string;
  typing: string;
  placeholder: string;
  totalLabel: string;
}) {
  const [shown, setShown] = useState(0);
  const [isTyping, setIsTyping] = useState(false);

  useEffect(() => {
    let timers: number[] = [];
    const later = (fn: () => void, ms: number) => timers.push(window.setTimeout(fn, ms));
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const play = () => {
      timers = [];
      later(() => {
        setShown(0);
        setIsTyping(false);
      }, 0);
      let t = 500;
      lines.forEach((line, i) => {
        if (line.from !== "in") {
          later(() => setIsTyping(true), t);
          t += BOT_TYPING_MS;
        }
        later(() => {
          setIsTyping(false);
          setShown(i + 1);
        }, t);
        t += line.from === "invoice" ? PAUSE_MS * 1.6 : PAUSE_MS;
      });
      later(play, t + LOOP_PAUSE_MS);
    };

    if (reduced) later(() => setShown(lines.length), 0);
    else play();
    return () => timers.forEach((id) => window.clearTimeout(id));
  }, [lines]);

  return (
    <div className="relative mx-auto w-[300px] rounded-[2.6rem] border border-black/10 bg-[#1c1b18] p-2 shadow-[0_30px_60px_-20px_rgba(28,27,24,0.45)]">
      <div className="absolute left-1/2 top-3 z-10 h-5 w-24 -translate-x-1/2 rounded-full bg-black" />
      <div className="overflow-hidden rounded-[2.1rem] bg-chat-bg">
        <div className="flex items-center gap-2 bg-[#075e54] px-3 pb-2.5 pt-9 text-white">
          <ChevronLeft className="size-5 opacity-80" aria-hidden />
          <span className="grid size-8 place-items-center rounded-full bg-white/20 text-sm font-semibold">
            {business.slice(0, 1)}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold leading-tight">{business}</p>
            <p className="text-[11px] leading-tight text-white/75">{isTyping ? typing : online}</p>
          </div>
        </div>

        <div
          className="flex h-[400px] flex-col justify-end gap-1.5 overflow-hidden px-2.5 py-3"
          aria-live="polite"
          style={{
            backgroundImage: "radial-gradient(rgba(0,0,0,0.05) 1px, transparent 1px)",
            backgroundSize: "14px 14px",
          }}
        >
          {lines.slice(0, shown).map((line, i) => (
            <Bubble key={`${i}-${line.from}`} line={line} totalLabel={totalLabel} />
          ))}
          {isTyping && (
            <div className="lp-pop flex w-14 items-center justify-center gap-1 self-start rounded-2xl rounded-tl-sm bg-white px-3 py-2.5 shadow-sm">
              <span className="lp-dot size-1.5 rounded-full bg-gray-400" />
              <span className="lp-dot size-1.5 rounded-full bg-gray-400 [animation-delay:150ms]" />
              <span className="lp-dot size-1.5 rounded-full bg-gray-400 [animation-delay:300ms]" />
            </div>
          )}
        </div>

        <div className="flex items-center gap-2 bg-[#f0f0f0] px-2.5 py-2">
          <div className="flex h-9 flex-1 items-center gap-2 rounded-full bg-white px-3 text-sm text-gray-400">
            <span className="flex-1">{placeholder}</span>
            <Paperclip className="size-4" aria-hidden />
          </div>
          <span className="grid size-9 place-items-center rounded-full bg-[#00a884] text-white">
            <Mic className="size-4" aria-hidden />
          </span>
        </div>
      </div>
    </div>
  );
}

function Bubble({ line, totalLabel }: { line: ChatLine; totalLabel: string }) {
  if (line.from === "invoice") {
    return (
      <div className="lp-pop max-w-[85%] self-start overflow-hidden rounded-2xl rounded-tl-sm bg-white text-[12.5px] shadow-sm">
        <div className="flex items-center gap-2 bg-brand px-3 py-2 font-semibold text-white">
          <FileText className="size-4" aria-hidden />
          {line.number}
          <span className="ml-auto rounded bg-white/25 px-1.5 text-[10px]">PDF</span>
        </div>
        <div className="space-y-1 px-3 py-2 text-gray-700">
          {line.lines.map(([label, amount]) => (
            <div key={label} className="flex justify-between gap-3">
              <span>{label}</span>
              <span className="whitespace-nowrap tabular-nums">{amount}</span>
            </div>
          ))}
          <div className="flex justify-between gap-3 border-t border-gray-200 pt-1 font-semibold text-gray-900">
            <span>{totalLabel}</span>
            <span className="whitespace-nowrap tabular-nums">{line.total}</span>
          </div>
        </div>
      </div>
    );
  }
  const mine = line.from === "in";
  return (
    <div
      className={`lp-pop max-w-[82%] rounded-2xl px-3 py-1.5 text-[13px] leading-snug text-gray-900 shadow-sm ${
        mine ? "self-end rounded-tr-sm bg-chat-out" : "self-start rounded-tl-sm bg-white"
      }`}
    >
      {line.text}
      {mine && <CheckCheck className="-mb-0.5 ml-1 inline size-3.5 text-sky-500" aria-hidden />}
    </div>
  );
}
