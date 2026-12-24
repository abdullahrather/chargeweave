import type { Dictionary } from "@/i18n/dictionaries";
import type { Permission, Role, RoleOut } from "./api/client";

type HasRole = Pick<RoleOut, "role" | "own_role">;
type WithRole = Pick<RoleOut, "role" | "own_role" | "permissions">;

const names = (t: Dictionary): Partial<Record<Role, { name: string; text: string }>> => t.roles;

export const roleName = (t: Dictionary, { role, own_role }: HasRole): string => own_role?.name ?? names(t)[role]?.name ?? role;

/** What a role is about, in a few words. */
export const roleText = (t: Dictionary, { role, permissions }: WithRole): string =>
  names(t)[role]?.text ?? (permissions.map((permission) => t.permissions[permission].name).join(", ") || t.ownRoles.nothing);

/** All permissions, in the order in which they are shown. */
export const allPermissions = (t: Dictionary) => Object.keys(t.permissions) as Permission[];

/** Whether somebody may give this to others, or take it from them. The API refuses the rest. */
export const within = (mine: WithRole, other: WithRole): boolean =>
  mine.role === "owner" || (other.role !== "owner" && other.permissions.every((permission) => mine.permissions.includes(permission)));

/** What a form sends for a role: the name of a usual one, or the id of one of the organisation's own. */
export const roleKey = ({ role, own_role }: HasRole): string => own_role?.id ?? role;

export const roleOfKey = (key: string): { role: Role; own_role_id?: string } =>
  ["owner", "operator", "technician", "viewer"].includes(key) ? { role: key as Role } : { role: "own", own_role_id: key };
