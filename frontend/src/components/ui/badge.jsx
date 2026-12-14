import * as React from "react"
import { cva } from "class-variance-authority";

import { cn } from "@/lib/utils"

/*
 * Badge — status pill, not a button: no shadow, no hover. Sentence case
 * text at the call site; color carries the meaning, words confirm it.
 */
const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-semibold leading-none",
  {
    variants: {
      variant: {
        default: "border-transparent bg-sage text-pine-dark",
        secondary: "border-line bg-mist text-ink-soft",
        success: "border-emerald-200 bg-emerald-50 text-emerald-700",
        warning: "border-amber-200 bg-amber-50 text-amber-800",
        info: "border-sky-200 bg-sky-50 text-sky-700",
        destructive: "border-rose-200 bg-rose-50 text-rose-700",
        coral: "border-transparent bg-coral text-white",
        outline: "border-line bg-white text-ink-soft",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

function Badge({
  className,
  variant,
  ...props
}) {
  return (<span className={cn(badgeVariants({ variant }), className)} {...props} />);
}

export { Badge, badgeVariants }
