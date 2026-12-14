import * as React from "react"

import { cn } from "@/lib/utils"

const Textarea = React.forwardRef(({ className, ...props }, ref) => {
  return (
    <textarea
      className={cn(
        "flex min-h-24 w-full rounded-md border border-line bg-white px-3 py-2.5 text-base leading-relaxed text-ink shadow-none transition-colors placeholder:text-ink-soft/70 focus-visible:border-pine focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre disabled:cursor-not-allowed disabled:bg-mist disabled:opacity-60 aria-[invalid=true]:border-rose-600 aria-[invalid=true]:focus-visible:border-rose-600 md:text-sm",
        className
      )}
      ref={ref}
      {...props} />
  );
})
Textarea.displayName = "Textarea"

export { Textarea }
