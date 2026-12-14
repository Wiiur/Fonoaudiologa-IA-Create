import * as React from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva } from "class-variance-authority";

import { cn } from "@/lib/utils"

/*
 * Button — pine is the working primary. `coral` is the single hero CTA of
 * a view (max one per screen). Default/icon sizes are 44px targets;
 * `sm` (40px) is for dense desktop toolbars only.
 */
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre focus-visible:ring-offset-2 focus-visible:ring-offset-white disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-[18px] [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-pine text-white hover:bg-pine-dark active:bg-pine-dark",
        coral:
          "bg-coral text-white hover:bg-[#A8431F] active:bg-[#A8431F]",
        destructive:
          "bg-rose-600 text-white hover:bg-rose-700 active:bg-rose-700",
        outline:
          "border border-line bg-white text-ink hover:bg-mist hover:text-pine-dark",
        secondary:
          "bg-sage text-ink hover:bg-sage/70 hover:text-pine-dark",
        ghost:
          "text-ink-soft hover:bg-mist hover:text-ink",
        link:
          "text-pine underline-offset-4 hover:text-pine-dark hover:underline",
      },
      size: {
        default: "h-11 px-4 py-2",
        sm: "h-10 px-3 text-[13px]",
        lg: "h-12 px-6 text-base",
        icon: "h-11 w-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

const Button = React.forwardRef(({ className, variant, size, asChild = false, ...props }, ref) => {
  const Comp = asChild ? Slot : "button"
  return (
    <Comp
      className={cn(buttonVariants({ variant, size, className }))}
      ref={ref}
      {...props} />
  );
})
Button.displayName = "Button"

export { Button, buttonVariants }
