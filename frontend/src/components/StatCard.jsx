import * as React from "react";
import { cn } from "@/lib/utils";

/*
 * StatCard — one number, one label, one hint. Border, no shadow, no
 * gradient. `tone` only tints the icon chip; the value stays ink so the
 * hierarchy is the number, not the color. Coral/ochre tones are graphic
 * accents — don't use them for routine KPIs.
 */
const TONES = {
  pine: "bg-sage text-pine-dark",
  coral: "bg-rose-50 text-coral",
  ochre: "bg-amber-50 text-amber-700",
  info: "bg-sky-50 text-sky-700",
  danger: "bg-rose-50 text-rose-700",
  neutral: "bg-mist text-ink-soft",
};

export function StatCard({ label, value, hint, icon: Icon, tone = "pine", className, children }) {
  return (
    <div className={cn("card-clinical", className)}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-ink-soft">{label}</p>
        {Icon ? (
          <span
            className={cn(
              "flex h-9 w-9 shrink-0 items-center justify-center rounded-md",
              TONES[tone] || TONES.pine
            )}
          >
            <Icon size={18} aria-hidden="true" />
          </span>
        ) : null}
      </div>
      <p className="mt-2 font-heading text-3xl font-semibold leading-none tabular-nums text-ink">
        {value}
      </p>
      {hint ? <p className="mt-2 text-sm text-ink-soft">{hint}</p> : null}
      {children}
    </div>
  );
}

export default StatCard;
