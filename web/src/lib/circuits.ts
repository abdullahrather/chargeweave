import type { Circuit } from "./api/client";

/** Each circuit followed by those it feeds, with how deep it is. */
export function circuitTree<C extends Pick<Circuit, "id" | "parent_id">>(circuits: C[]): { circuit: C; depth: number }[] {
  const fedBy = Map.groupBy(circuits, (circuit) => circuit.parent_id);
  const from = (parent: string | null, depth: number): { circuit: C; depth: number }[] =>
    (fedBy.get(parent) ?? []).flatMap((circuit) => [{ circuit, depth }, ...from(circuit.id, depth + 1)]);
  return from(null, 0);
}

/** The phases a station's own L1, L2 and L3 can be on, or the only one it has. */
export const PHASES = ["L1L2L3", "L2L3L1", "L3L1L2", "L1L3L2", "L2L1L3", "L3L2L1", "L1", "L2", "L3"] as const;

export const phasesOf = (phases: string) => phases.match(/L\d/g)!.join(" ");
