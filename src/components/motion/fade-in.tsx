import type { CSSProperties, ReactNode } from "react";

import { cn } from "@/lib/utils";

type FadeInProps = {
  children: ReactNode;
  delay?: number;
  duration?: number;
  y?: number;
  className?: string;
};

/**
 * Fades its content in while it rises `y` pixels. A CSS animation (.fade-in
 * in globals.css), so it starts with the first paint, before any JavaScript
 * runs, and costs a phone nothing to play. People who ask for less motion
 * keep the fade without the movement.
 */
export function FadeIn({ children, delay = 0, duration = 1000, y = 12, className }: FadeInProps) {
  return (
    <div
      className={cn("fade-in", className)}
      style={
        {
          "--fade-in-y": `${y}px`,
          animationDelay: `${delay}ms`,
          animationDuration: `${duration}ms`,
        } as CSSProperties
      }
    >
      {children}
    </div>
  );
}
