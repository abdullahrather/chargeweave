import type { Site } from '@/lib/api/client';
import { describeTimes, kilowatts, money, unitPrice } from '@/lib/format';
import { boundsOf, fits, groupSites, sectionOf } from '@/lib/map';

const site = (id: string, latitude: number, longitude: number, more: Partial<Site> = {}): Site => ({
  id,
  name: id,
  address: 'Kiel',
  position: { latitude, longitude },
  points: 2,
  free: 1,
  kilowatts: 50,
  plugs: ['ccs'],
  ...more,
});

test('finds what a driver looks for', () => {
  const full = site('a', 54, 10, { free: 0 });
  const silent = site('b', 54, 10, { kilowatts: null, plugs: [] });
  expect(fits(full, { freeNow: false })).toBe(true);
  expect(fits(full, { freeNow: true })).toBe(false);
  expect(fits(full, { freeNow: false, plug: 'ccs', kilowatts: 50 })).toBe(true);
  expect(fits(full, { freeNow: false, plug: 'type_2' })).toBe(false);
  expect(fits(full, { freeNow: false, kilowatts: 150 })).toBe(false);
  // Sites that don't say what they have are shown only to those who don't ask.
  expect(fits(silent, { freeNow: true })).toBe(true);
  expect(fits(silent, { freeNow: false, kilowatts: 11 })).toBe(false);
});

test('puts sites together that are close on the map, and apart when it is zoomed in', () => {
  const sites = [site('a', 54.32, 10.13), site('b', 54.34, 10.15), site('c', 48.14, 11.58)];
  const names = (zoom: number) => groupSites(sites, zoom).map((group) => group.sites.map(({ id }) => id).join(''));
  expect(names(0)).toEqual(['abc']);
  expect(names(6)).toEqual(['ab', 'c']);
  expect(names(14)).toEqual(['a', 'b', 'c']);
  expect(boundsOf(sites)).toEqual([10.13, 48.14, 11.58, 54.34]);
});

test('brings the edges of the map back to the globe', () => {
  expect(sectionOf([170, -10, 200, 10])).toEqual({ south: -10, west: 170, north: 10, east: -160 });
  expect(sectionOf([-250, -95, 300, 95])).toEqual({ south: -90, west: -180, north: 90, east: 180 });
});

test('writes prices and powers as people in both languages do', () => {
  expect(kilowatts('en', 3.7)).toBe('3.7\u00a0kW');
  expect(kilowatts('de', 3.7)).toBe('3,7\u00a0kW');
  expect(money('en', 5000, 'EUR')).toBe('€50.00');
  expect(unitPrice('de', 0.2913, 'EUR')).toBe('0,2913\u00a0€');
  const times = { from_time: '22:00:00', until_time: '06:00:00', weekdays: [6, 5], from_day: { month: 4, day: 1 }, until_day: { month: 9, day: 30 } };
  expect(describeTimes('en', times)).toBe('22:00–06:00 · Sat, Sun · 1 Apr – 30 Sept');
  expect(describeTimes('en', null)).toBe('');
});
