import { said, table } from "./pages";

/** What was measured, taken from the pages that say how. */

const load = "docs/load-test.md";
const bench = "bench/README.md";

export const headlines = [
  { figure: said(load, "5,000"), what: "simulated stations at once, on one laptop", page: "results/load-test" },
  { figure: said(load, "86,677.814 kWh"), what: "counted by the stations, and the same by the server, after a gateway was killed", page: "results/load-test" },
  { figure: said(bench, "26.6 % less"), what: "for a kWh at the exchange than when all cars charge at once", page: "results/optimiser" },
  { figure: said("docs/assistant.md", "13 of the 14"), what: "test questions passed by a small AI model on one graphics card", page: "assistant" },
];

const percent = (cell: string) => Number(cell.replace(",", ".").replace(/[^\d.]/g, ""));

export const rules = table(bench, "| Rule | Price of a kWh | Compared with equal shares | Cars that left short | Starts per car |").map(([rule, price, , short]) => ({
  rule: rule.split(":")[0],
  price: percent(price),
  short: Number(short.replace(",", "")),
}));

export const vans = table(bench, "| Connection | Equal shares | Cheapest quarters first | Optimiser | **Optimiser, and who would be short comes first** | At least missing |").map(([connection, equal, , , best]) => ({
  connection: connection.split(",")[0],
  equal: parseInt(equal),
  best: parseInt(best),
}));

export const kept = table(load, "| | By the stations | By the server |");

export const tried = [
  { what: "Charger software by others", how: "EVerest and Solidstudio's virtual charge point, over OCPP 1.6, 2.0.1 and 2.1", not: "Physical chargers" },
  { what: "Cars", how: "EVerest's simulated car, with Plug and Charge too", not: "Real cars" },
  { what: "Roaming", how: "Two servers of our own, and IZIVIA's OCPI toolkit for 2.2.1", not: "A network in operation" },
  { what: "Payments", how: "A stand-in for Stripe", not: "Stripe itself" },
  { what: "Single sign-on", how: "Keycloak, with OpenID Connect and SAML", not: "Microsoft, Okta or Google" },
  { what: "The apps", how: "An Android emulator, through a whole visit", not: "Phones in daily use, iOS" },
  { what: "The assistant", how: "qwen3.5:9b, a small local model", not: "Claude, for which it is made" },
  { what: "Running it", how: "Docker Compose, and a small Kubernetes cluster in CI", not: "A server with real visitors" },
];
