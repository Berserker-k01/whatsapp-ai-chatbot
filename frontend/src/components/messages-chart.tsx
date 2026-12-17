"use client";

import { useState } from "react";
import { usePreferences } from "@/components/providers";
import type { DayCount } from "@/lib/api";

/** Messages per day. */
export function MessagesChart({ data, title }: { data: DayCount[]; title?: string }) {
  const { t, number } = usePreferences();
  return (
    <BarChart
      title={title ?? t.dashboard.chartTitle}
      caption={t.dashboard.chartCaption}
      valueLabel={t.dashboard.messages}
      data={data.map((d) => ({ date: d.date, value: d.count }))}
      formatValue={(v) => `${number(v)} ${t.dashboard.messages}`}
      formatTick={number}
    />
  );
}

/**
 * Single-series bar chart of one value per day, with a hover tooltip and a table view.
 * `formatTick` keeps axis labels short (e.g. compact money).
 */
export function BarChart({
  data,
  title,
  caption,
  valueLabel,
  formatValue,
  formatTick,
  formatDate,
  formatFullDate,
}: {
  data: { date: string; value: number }[];
  title: string;
  caption: string;
  valueLabel: string;
  formatValue: (v: number) => string;
  formatTick: (v: number) => string;
  formatDate?: (iso: string) => string;
  formatFullDate?: (iso: string) => string;
}) {
  const { t, locale } = usePreferences();
  const [hover, setHover] = useState<number | null>(null);
  const [asTable, setAsTable] = useState(false);

  const dayLabel = (iso: string) =>
    formatDate
      ? formatDate(iso)
      : new Intl.DateTimeFormat(locale, { weekday: "short", day: "numeric", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
  const fullDate = (iso: string) =>
    formatFullDate
      ? formatFullDate(iso)
      : new Intl.DateTimeFormat(locale, { dateStyle: "full", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));

  const max = Math.max(...data.map((d) => d.value), 0);
  // Round the axis up to an even, friendly number so the middle gridline is a whole value.
  const unit = Math.max(2, 2 * Math.pow(10, Math.floor(Math.log10(Math.max(max, 1))) - 1));
  const top = Math.max(4, Math.ceil(max / unit) * unit);
  const ticks = [0, top / 2, top];
  const step = data.length <= 12 ? 1 : Math.ceil(data.length / 10);

  return (
    <section className="rounded-2xl border border-border bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold">{title}</h2>
          <p className="text-xs text-muted">{caption}</p>
        </div>
        <button type="button" onClick={() => setAsTable((v) => !v)} className="rounded-lg border border-border px-2.5 py-1 text-xs hover:bg-background">
          {asTable ? t.dashboard.showChart : t.dashboard.showTable}
        </button>
      </div>

      {asTable ? (
        <table className="mt-4 w-full text-sm">
          <thead>
            <tr className="text-left text-muted">
              <th className="py-1 font-medium">{t.dashboard.date}</th>
              <th className="py-1 text-right font-medium">{valueLabel}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.date} className="border-t border-border">
                <td className="py-1.5">{fullDate(d.date)}</td>
                <td className="py-1.5 text-right tabular-nums">{formatValue(d.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="mt-4 flex gap-2">
          {/* y-axis */}
          <div className="relative h-48 w-12 shrink-0 text-right text-[11px] text-muted">
            {ticks.map((v) => (
              <span key={v} className="absolute right-0 tabular-nums" style={{ bottom: `${(v / top) * 100}%`, transform: "translateY(50%)" }}>
                {formatTick(v)}
              </span>
            ))}
          </div>
          <div className="flex-1">
            <div className="relative h-48">
              {ticks.map((v) => (
                <div key={v} className="absolute inset-x-0 border-t border-border" style={{ bottom: `${(v / top) * 100}%` }} />
              ))}
              <div className="absolute inset-0 flex items-end gap-[2px]">
                {data.map((d, i) => (
                  <div
                    key={d.date}
                    className="relative flex h-full flex-1 items-end justify-center"
                    onMouseEnter={() => setHover(i)}
                    onMouseLeave={() => setHover(null)}
                  >
                    <div
                      className="w-full max-w-10 rounded-t bg-series-1 transition-opacity"
                      style={{ height: `${(d.value / top) * 100}%`, opacity: hover === null || hover === i ? 1 : 0.55 }}
                    />
                    {hover === i && (
                      <div className="pointer-events-none absolute bottom-full z-10 mb-1 whitespace-nowrap rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs shadow-md">
                        <p className="text-muted">{fullDate(d.date)}</p>
                        <p className="font-semibold tabular-nums">{formatValue(d.value)}</p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
            <div className="mt-2 flex gap-[2px] text-center text-[11px] text-muted">
              {data.map((d, i) => (
                <span key={d.date} className="flex-1 truncate">
                  {i % step === 0 ? dayLabel(d.date) : ""}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
