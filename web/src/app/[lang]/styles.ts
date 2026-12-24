/** Class names shared by links and buttons, so every action on the site looks the same. */

const variants = {
  primary: "bg-primary text-on-primary hover:bg-primary-hover",
  secondary: "border border-line bg-surface hover:bg-hover",
  danger: "border border-line bg-surface text-danger hover:bg-danger-soft",
};

export function buttonClass(variant: keyof typeof variants = "primary", size: "md" | "sm" = "md"): string {
  const sizes = size === "sm" ? "h-9 px-3 text-sm" : "h-11 px-5";
  return `inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-[background-color,scale] duration-150 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-60 ${sizes} ${variants[variant]}`;
}

export const linkClass = "font-medium text-link underline-offset-4 hover:underline";

export const inputClass =
  "h-11 w-full rounded-lg border border-input bg-surface px-3 transition-[border-color] duration-150 hover:border-foreground aria-invalid:border-danger";

export const cardClass = "rounded-xl border border-line bg-surface shadow-xs";

/** Up to two letters for an avatar: the first and last names' initials. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const letters = [words[0], words.length > 1 ? words[words.length - 1] : ""].map((word) => [...(word ?? "")][0] ?? "");
  return letters.join("").toLocaleUpperCase() || "?";
}

/** Around the state that a list can be narrowed down to. */
export const chipClass = "block rounded-full hover:bg-hover [&:hover>span]:bg-hover aria-[current]:ring-2 aria-[current]:ring-link";
