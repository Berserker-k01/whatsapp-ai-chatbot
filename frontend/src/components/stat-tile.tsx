import { ArrowDown, ArrowUp, type LucideIcon } from "lucide-react";

type Props = {
  label: string;
  value: string;
  icon: LucideIcon;
  /** Signed percentage vs the named period; omitted when there is nothing to compare. */
  delta?: { pct: number; period: string };
};

export function StatTile({ label, value, icon: Icon, delta }: Props) {
  const up = delta && delta.pct >= 0;
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex items-center gap-2">
        <span className="grid size-8 place-items-center rounded-lg bg-brand-soft text-brand">
          <Icon className="size-4" aria-hidden />
        </span>
        <p className="text-sm text-muted">{label}</p>
      </div>
      <p className="mt-3 text-2xl font-semibold tabular-nums">{value}</p>
      {delta ? (
        <p className={`mt-1 flex items-center gap-1 text-xs ${up ? "text-good" : "text-critical"}`}>
          {up ? <ArrowUp className="size-3" aria-hidden /> : <ArrowDown className="size-3" aria-hidden />}
          <span className="font-medium">{Math.abs(delta.pct).toFixed(1)}%</span>
          <span className="text-muted">{delta.period}</span>
        </p>
      ) : (
        <p className="mt-1 text-xs text-muted">&nbsp;</p>
      )}
    </div>
  );
}
