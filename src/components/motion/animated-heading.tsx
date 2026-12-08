import type { ElementType } from "react";

import { cn } from "@/lib/utils";

type AnimatedHeadingProps = {
  text: string;
  as?: ElementType;
  className?: string;
  /** Extra classes per line, by line index (e.g. a colour for one line). */
  lineClassNames?: string[];
  delay?: number;
  stagger?: number;
  duration?: number;
};

/**
 * A heading whose letters slide in one after another. Each letter is a CSS
 * animation (.letter-in in globals.css) with its own delay: one JavaScript
 * animation per letter kept a phone's main thread busy for most of a second
 * on the landing page. People who ask for less motion keep the fade without
 * the slide.
 */
export function AnimatedHeading({
  text,
  as: Component = "h1",
  className,
  lineClassNames,
  delay = 200,
  stagger = 30,
  duration = 500,
}: AnimatedHeadingProps) {
  const lines = text.split("\n");

  let charIndex = 0;

  return (
    <Component className={className}>
      {lines.map((line, lineIndex) => (
        <span key={lineIndex} className={cn("block", lineClassNames?.[lineIndex])}>
          {/* Each word is kept whole, so a narrow screen wraps between words
              rather than between two animated letters. */}
          {line.split(/(\s+)/).map((word, wordIndex) => (
            <span key={wordIndex} className="inline-block whitespace-nowrap">
              {Array.from(word).map((char) => {
                const index = charIndex++;
                return (
                  <span
                    key={index}
                    className="letter-in"
                    style={{
                      animationDelay: `${delay + index * stagger}ms`,
                      animationDuration: `${duration}ms`,
                      whiteSpace: char === " " ? "pre" : "normal",
                    }}
                  >
                    {char}
                  </span>
                );
              })}
            </span>
          ))}
        </span>
      ))}
    </Component>
  );
}
