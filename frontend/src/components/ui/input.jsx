import * as React from "react"

import { cn } from "@/lib/utils"

const Input = React.forwardRef(({ className, type, ...props }, ref) => {
  return (
    <input
      type={type}
      className={cn(
        "flex h-11 w-full rounded-md border border-line bg-white px-3 py-2 text-base text-ink shadow-none transition-colors file:border-0 file:bg-transparent file:text-sm file:font-semibold file:text-pine placeholder:text-ink-soft/70 focus-visible:border-pine focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre disabled:cursor-not-allowed disabled:bg-mist disabled:opacity-60 aria-[invalid=true]:border-rose-600 aria-[invalid=true]:focus-visible:border-rose-600 md:text-sm",
        className
      )}
      ref={ref}
      {...props} />
  );
})
Input.displayName = "Input"

export { Input }
