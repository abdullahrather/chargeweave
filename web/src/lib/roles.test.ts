import { expect, it } from "vitest";
import { getDictionary } from "@/i18n/dictionaries";
import type { Permission, Role } from "./api/client";
import { roleKey, roleName, roleOfKey, roleText, within } from "./roles";

const t = getDictionary("en");
const usual = (role: Role, ...permissions: Permission[]) => ({ role, own_role: null, permissions });
const own = (name: string, ...permissions: Permission[]) => ({ role: "own" as const, own_role: { id: "0197", name }, permissions });

it("calls a role by its name", () => {
  expect(roleName(t, usual("viewer"))).toBe("Viewer");
  expect(roleName(t, own("owner"))).toBe("owner");
  expect(roleText(t, own("Yard", "tickets.work", "audit.see"))).toBe("Tickets and alarms, History");
  expect(roleText(t, own("Yard"))).toBe("Sees the network, nothing more");
});

it("lets nobody give more than they have", () => {
  const office = own("Office", "members.manage", "tickets.work");
  expect(within(office, own("Yard", "tickets.work"))).toBe(true);
  expect(within(office, usual("viewer", "business.see"))).toBe(false);
  // Also without a single permission more, only owners make owners.
  expect(within(office, usual("owner"))).toBe(false);
  expect(within(usual("owner"), usual("owner", "audit.see"))).toBe(true);
});

it("sends a usual role by its name and an own one by its id", () => {
  for (const role of [usual("technician"), own("Yard")]) {
    const { role: sent, own_role_id } = roleOfKey(roleKey(role));
    expect([sent, own_role_id]).toEqual([role.role, role.own_role?.id]);
  }
});
