import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { ModelSetting, StationSetting } from "@/lib/api/client";
import { settingState, type SettingState } from "@/lib/setting-state";
import type { Tone } from "@/lib/station-state";
import { State } from "./state";

const TONES: Record<SettingState, Tone> = {
  right: "free",
  restart: "busy",
  asked: "active",
  later: "off",
  refused: "danger",
  still: "danger",
  different: "danger",
  missing: "off",
  untold: "off",
  unread: "off",
};

/** An empty value has to be seen, too. */
const shown = (t: Dictionary, value: string) => value || t.stationSettings.empty;

/** How many stations have a setting as it should be. */
export function Counts({ t, setting }: { t: Dictionary; setting: ModelSetting }) {
  const s = t.stationSettings;
  const counts: [Tone, string, number][] = [
    ["free", s.right, setting.as_wanted],
    ["danger", s.different, setting.different],
    ["off", s.missing, setting.unknown],
    ["off", s.unread, setting.not_read],
  ];
  return (
    <span className="flex flex-wrap gap-2">
      {counts
        .filter(([, , count]) => count > 0)
        .map(([tone, label, count]) => (
          <State key={label} tone={tone}>
            <span className="tabular-nums">{count}</span> {label}
          </State>
        ))}
    </span>
  );
}

/** The settings of one station, with what they should be where they aren't. */
export function Settings({ t, settings, online }: { t: Dictionary; settings: StationSetting[]; online: boolean }) {
  const s = t.stationSettings;
  return (
    <ul className="flex flex-col gap-3 text-sm">
      {settings.map((setting) => {
        const state = settingState(setting, online);
        return (
          <li key={setting.name} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1.5">
            <span className="min-w-0">
              <span className="block font-medium wrap-anywhere">{setting.name}</span>
              <span className="block text-muted wrap-anywhere">
                {setting.said === null ? fill(s.shouldBe, { value: shown(t, setting.wanted) }) : shown(t, setting.said)}
                {setting.same === false && ` · ${fill(s.shouldBe, { value: shown(t, setting.wanted) })}`}
              </span>
            </span>
            <State tone={TONES[state]}>
              {s.states[state]}
              {state === "refused" && ` (${setting.answer})`}
            </State>
          </li>
        );
      })}
    </ul>
  );
}
