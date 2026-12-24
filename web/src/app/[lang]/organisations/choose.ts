import { useState, type FocusEvent, type KeyboardEvent, type PointerEvent } from "react";
import { nearest } from "@/lib/curve";

/**
 * Picks one of the values in a chart, with the pointer or the arrow keys. `across` is where they are, in
 * percent of the width, and `first` the one the keyboard begins with.
 */
export function useChoice(across: number[], first: number) {
  const [chosen, setChosen] = useState<number | null>(null);
  const last = across.length - 1;
  // The page reads its data again, and there may be fewer values than before.
  const shown = chosen === null ? null : Math.min(chosen, last);

  function point({ clientX, currentTarget }: PointerEvent<HTMLElement>) {
    const { left, width } = currentTarget.getBoundingClientRect();
    setChosen(nearest(across, ((clientX - left) / width) * 100));
  }

  function move(event: KeyboardEvent) {
    const now = shown ?? first;
    const next = { ArrowLeft: now - 1, ArrowDown: now - 1, ArrowRight: now + 1, ArrowUp: now + 1, Home: 0, End: last }[event.key];
    if (event.key === "Escape") setChosen(null);
    if (next === undefined) return;
    event.preventDefault();
    setChosen(Math.min(last, Math.max(0, next)));
  }

  return {
    shown,
    slider: {
      role: "slider",
      tabIndex: 0,
      "aria-valuemin": 0,
      "aria-valuemax": last,
      "aria-valuenow": shown ?? first,
      onPointerMove: point,
      onPointerDown: point,
      onPointerLeave: () => setChosen(null),
      onFocus: (event: FocusEvent) => event.currentTarget.matches(":focus-visible") && setChosen(first),
      onBlur: () => setChosen(null),
      onKeyDown: move,
    },
  } as const;
}
