import type { GuestPointState } from "@/lib/api/client";
import type { Tone } from "@/lib/station-state";

export const TONES: Record<GuestPointState, Tone> = { free: "free", in_use: "active", out_of_order: "danger", offline: "off" };
