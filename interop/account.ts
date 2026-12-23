/** Makes a throwaway account with an organisation, and prints them as settings for a shell. */
import { call, newAddress, newPerson, password } from "../web/e2e/people.ts";

const email = newAddress("mira");
const token = await newPerson("Mira Kowalski", email);
const { id } = await call<{ id: string }>("POST", "/organisations", { name: "Check" }, token);
console.log(`export CHARGEWEAVE_EMAIL='${email}' CHARGEWEAVE_PASSWORD='${password}' ORGANISATION=${id}`);
