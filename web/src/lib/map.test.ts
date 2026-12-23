import { expect, it } from "vitest";
import { groupPlaces, readPosition, sumCounts, writePosition } from "./map";

it.each([
  ["54.3233, 10.1394", 54.3233, 10.1394],
  [" 54.3233 10.1394 ", 54.3233, 10.1394],
  ["54,3233; 10,1394", 54.3233, 10.1394],
  ["54,3233 10,1394", 54.3233, 10.1394],
  ["54,3233, 10,1394", 54.3233, 10.1394],
  ["-33.86°, 151.21°", -33.86, 151.21],
  ["54, 10", 54, 10],
])("reads %s", (text, latitude, longitude) => {
  expect(readPosition(text)).toEqual({ latitude, longitude });
});

it.each(["", "Kiel", "54.3", "91, 10", "54, 181", "54.3, 10.1, 3", "54.3, east"])("doesn't take %j for a position", (text) => {
  expect(readPosition(text)).toBeNull();
});

it("reads what it writes", () => {
  const position = { latitude: -33.85678, longitude: 151.2 };
  expect(writePosition(position)).toBe("-33.85678, 151.20000");
  expect(readPosition(writePosition(position))).toEqual(position);
});

const at = (id: string, latitude: number, longitude: number) => ({ id, position: { latitude, longitude } });
const ids = (groups: { places: { id: string }[] }[]) => groups.map(({ places }) => places.map(({ id }) => id).join(""));

it("puts places together that are close on the map, and apart when it is zoomed in", () => {
  const places = [at("a", 54.32, 10.13), at("b", 54.34, 10.15), at("c", 48.14, 11.58)];
  expect(ids(groupPlaces(places, 5))).toEqual(["ab", "c"]);
  expect(ids(groupPlaces(places, 13))).toEqual(["a", "b", "c"]);
  const [group] = groupPlaces(places, 5);
  expect(group.position.latitude).toBeCloseTo(54.33);
  expect(group.position.longitude).toBeCloseTo(10.14);
});

it("leaves no places in different groups on top of each other's first place, and loses none", () => {
  const places = Array.from({ length: 5000 }, (_, i) => at(String(i), 47 + ((i * 7919) % 8000) / 1000, 6 + ((i * 104729) % 9000) / 1000));
  const groups = groupPlaces(places, 6);
  expect(groups.flatMap((group) => group.places)).toHaveLength(5000);
  const firsts = groups.map(({ places: [first] }) => first);
  expect(groupPlaces(firsts, 6)).toHaveLength(groups.length);
});

it("copes with the poles", () => {
  expect(groupPlaces([at("n", 90, 0), at("s", -90, 0)], 2)).toHaveLength(2);
});

it("adds up what charging points do", () => {
  const counts = { free: 1, charging: 2, busy: 0, out_of_order: 3, offline: 1 };
  expect(sumCounts([counts, counts])).toEqual({ free: 2, charging: 4, busy: 0, out_of_order: 6, offline: 2 });
  expect(sumCounts([])).toEqual({ free: 0, charging: 0, busy: 0, out_of_order: 0, offline: 0 });
});
