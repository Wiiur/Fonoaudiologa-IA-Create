import * as React from "react";
import { cn } from "@/lib/utils";
import { TickMark } from "@/components/TickMark";

/*
 * EmptyState — dashed-border placeholder for empty lists/sections.
 * `icon` is a lucide component; without one the TickMark signs the state.
 * `action` is usually a single outline/pine button (coral stays reserved
 * for the page's one primary CTA).
 */
export function EmptyState({ icon: Icon, title, description, action, className }) {
  return (
    <div
      className={cn(
        "flex flex-col items-center rounded-xl border border-dashed border-line bg-white px-6 py-10 text-center",
        className
      )}
    >
      {Icon ? (
        <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-sage text-pine-dark">
          <Icon size={22} aria-hidden="true" />
        </span>
      ) : (
        <TickMark size={40} className="mb-4 opacity-80" />
      )}
      <h2 className="font-heading text-lg font-semibold text-ink">{title}</h2>
      {description ? (
        <p className="mt-1 max-w-md text-sm leading-relaxed text-ink-soft">{description}</p>
      ) : null}
      {action ? <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  );
}

export default EmptyState;
