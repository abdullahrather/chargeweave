import { expect, it } from "vitest";
import { circuitTree, phasesOf } from "./circuits";

it("puts circuits below what feeds them", () => {
  const circuits = [
    { id: "a1", parent_id: "a" },
    { id: "b", parent_id: null },
    { id: "a", parent_id: null },
    { id: "a1x", parent_id: "a1" },
    { id: "a2", parent_id: "a" },
  ];
  const tree = circuitTree(circuits).map(({ circuit, depth }) => `${" ".repeat(depth)}${circuit.id}`);
  expect(tree).toEqual(["b", "a", " a1", "  a1x", " a2"]);
  expect(circuitTree([])).toEqual([]);
});

it("spaces out the phases", () => {
  expect(phasesOf("L2L3L1")).toBe("L2 L3 L1");
  expect(phasesOf("L3")).toBe("L3");
});
