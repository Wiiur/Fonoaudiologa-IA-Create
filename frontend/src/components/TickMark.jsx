import * as React from "react";
import { cn } from "@/lib/utils";

/*
 * TickMark — the Vox signature: five voice bars, the tallest in ochre.
 * Replaces the generic Activity-in-a-rounded-square logo. Use as the app
 * mark (sidebar/topbar) and sparingly as a graphic accent (empty states,
 * active-nav tick). Decorative by default; pass `label` to expose it to
 * assistive tech as an image.
 *
 * variant: "pine" (default, on light) | "ink" | "light" (on ink/pine)
 */
const BARS = [
  { x: 1, height: 8 },
  { x: 7.5, height: 14 },
  { x: 14, height: 20, accent: true },
  { x: 20.5, height: 11 },
  { x: 27, height: 16 },
];
const VIEW_W = 31.5;
const VIEW_H = 24;

const BAR_FILL = {
  pine: "#0E6B5C",
  ink: "#173F35",
  light: "#EEF3F0",
};

export function TickMark({ size = 28, variant = "pine", label, className, ...props }) {
  const barFill = BAR_FILL[variant] || BAR_FILL.pine;
  return (
    <svg
      width={size}
      height={Math.round((size * VIEW_H) / VIEW_W)}
      viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
      fill="none"
      role={label ? "img" : undefined}
      aria-label={label || undefined}
      aria-hidden={label ? undefined : true}
      focusable="false"
      className={cn("shrink-0", className)}
      {...props}
    >
      {BARS.map((bar) => (
        <rect
          key={bar.x}
          x={bar.x}
          y={(VIEW_H - bar.height) / 2}
          width="3.5"
          height={bar.height}
          rx="1.75"
          fill={bar.accent ? "#E9A13B" : barFill}
        />
      ))}
    </svg>
  );
}

export default TickMark;
