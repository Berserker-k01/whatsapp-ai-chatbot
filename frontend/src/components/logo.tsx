/** Wasell mark: a chat bubble holding a rising bar, for "sell on WhatsApp". */
export function Logo({ withName = true }: { withName?: boolean }) {
  return (
    <span className="flex items-center gap-2">
      <svg viewBox="0 0 32 32" className="size-8" aria-hidden>
        <path d="M16 3C8.8 3 3 8.4 3 15c0 2.4.8 4.7 2.1 6.6L4 28l6.6-1.8c1.6.8 3.5 1.3 5.4 1.3 7.2 0 13-5.4 13-12S23.2 3 16 3Z" fill="var(--brand)" />
        <rect x="10" y="16" width="3" height="5" rx="1" fill="#fff" />
        <rect x="14.5" y="12.5" width="3" height="8.5" rx="1" fill="#fff" />
        <rect x="19" y="9" width="3" height="12" rx="1" fill="#fff" />
      </svg>
      {withName && <span className="text-lg font-bold tracking-tight">Wasell</span>}
    </span>
  );
}
