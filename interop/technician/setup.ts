/**
 * A technician with a ticket, to try the app for technicians on a device. Prints what the scripts
 * beside this one need, as settings for a shell.
 */
import { randomUUID } from "node:crypto";
import { call, linkFromMail, newAddress, newPerson, password } from "../../web/e2e/people.ts";

type Made = { id: string };

const owner = await newPerson("Jonas Weber", newAddress("jonas"));
const { id } = await call<Made>("POST", "/organisations", { name: "Nordlicht Laden" }, owner);

const email = newAddress("mara");
const technician = await newPerson("Mara Lind", email);
await call("POST", `/organisations/${id}/invitations`, { email, role: "technician" }, owner);
const token = new URL(await linkFromMail(email, "invitation"), "http://web").searchParams.get("token");
await call("POST", "/invitations/accept", { token }, technician);
const { id: mara } = await call<Made>("GET", "/me", undefined, technician);

const site = await call<Made>("POST", `/organisations/${id}/sites`, { name: "Hafen West", address: "Kai 4, Kiel" }, owner);
const station = await call<Made>("POST", `/organisations/${id}/sites/${site.id}/stations`, { name: "Einfahrt", identity: "CW-1" }, owner);
const steps = [
  { text: "Housing and cable undamaged", answer: "check" },
  { text: "Insulation resistance", answer: "number", unit: "MΩ" },
  { text: "The new cable", answer: "photo" },
];
const checklist = await call<Made>("POST", `/organisations/${id}/checklists`, { name: "After a repair", steps }, owner);
const cable = await call<Made>("POST", `/organisations/${id}/parts`, { name: "Cable, 5 m", number: "AB-7" }, owner);
await call("POST", `/organisations/${id}/part-places`, { name: "Store" }, owner);
const van = await call<Made>("POST", `/organisations/${id}/part-places`, { name: "Van 1" }, owner);
const arrived = { kind: "arrived", part_id: cable.id, place_id: van.id, count: 4 };
await call("PUT", `/organisations/${id}/part-movements/${randomUUID()}`, arrived, owner);
const ticket = await call<Made>(
  "POST",
  `/organisations/${id}/tickets`,
  {
    title: "Cable is torn",
    description: "At the left socket, about a hand below the plug.",
    priority: "urgent",
    station_id: station.id,
    assigned_to: mara,
    checklist_id: checklist.id,
  },
  owner,
);
console.log(`EMAIL=${email}\nPASSWORD='${password}'\nTOKEN=${owner}\nTICKET=/organisations/${id}/tickets/${ticket.id}`);
