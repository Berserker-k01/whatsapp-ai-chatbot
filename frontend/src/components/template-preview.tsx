import type { BadgeTone } from "@/components/ui";
import type { TemplateStatus } from "@/lib/api";

export const TEMPLATE_TONE: Record<TemplateStatus, BadgeTone> = { draft: "neutral", pending: "warning", approved: "good", rejected: "critical" };

/** WhatsApp-style bubble showing a template with its header and footer. */
export function TemplatePreview({ header, body, footer }: { header?: string | null; body: string; footer?: string | null }) {
  return (
    <div className="rounded-xl bg-[#e5ddd5] p-3">
      <div className="max-w-sm rounded-lg rounded-tl-none bg-white px-3 py-2 text-sm shadow-sm">
        {header && <p className="mb-1 font-semibold">{header}</p>}
        <p className="whitespace-pre-wrap">
          {body.split(/(\{\{\s*\d+\s*\}\})/).map((part, i) =>
            /\{\{\s*\d+\s*\}\}/.test(part) ? (
              <span key={i} className="rounded bg-brand-soft px-1 font-medium text-brand-strong">
                {part}
              </span>
            ) : (
              part
            ),
          )}
        </p>
        {footer && <p className="mt-1 text-xs text-muted">{footer}</p>}
      </div>
    </div>
  );
}
