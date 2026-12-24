import type { Spot } from "@/lib/site-plan";

/** The squares of a site plan, the same where it is shown and where it is changed. */
export const squares = {
  board: "grid w-max gap-2",
  size: ({ columns, rows }: { columns: number; rows: number }, height = "6.5rem") => ({
    gridTemplateColumns: `repeat(${columns}, 9.5rem)`,
    gridTemplateRows: `repeat(${rows}, minmax(${height}, auto))`,
  }),
  at: ({ column, row }: Spot) => ({ gridColumn: column + 1, gridRow: row + 1 }),
};
