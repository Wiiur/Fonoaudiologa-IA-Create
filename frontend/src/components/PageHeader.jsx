import * as React from "react";
import { cn } from "@/lib/utils";
import { TickMark } from "@/components/TickMark";

/*
 * PageHeader — one title block per page: sentence-case heading, optional
 * short description, and the page actions on the right. Keep at most one
 * coral (primary CTA) button in `actions`; the rest outline/ghost.
 *
 * <PageHeader title="Pacientes" description="…" actions={<Button>…</Button>} />
 */
export function PageHeader({ eyebrow, title, description, actions, className, children }) {
  return (
    <div
      className={cn(
        "mb-6 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between",
        className
      )}
    >
      <div className="min-w-0">
        {eyebrow ? (
          <p className="mb-1 flex items-center gap-2 text-sm font-semibold text-pine">
            <TickMark size={18} />
            {eyebrow}
          </p>
        ) : null}
        <h1 className="font-heading text-2xl font-semibold leading-tight text-ink sm:text-3xl">
          {title}
        </h1>
        {description ? (
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-soft">{description}</p>
        ) : null}
        {children}
      </div>
      {actions ? (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  );
}

export default PageHeader;
