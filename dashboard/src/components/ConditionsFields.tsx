import type { Conditions } from "../api";
import { type Units } from "../units";
import { NumberField } from "./inputs";

// Garage vs trail conditions. Kept out of the SetupRequest state on purpose:
// they belong to the ride day, not the bike, so saving or loading a garage
// bike must not carry them. Stored in the browser, nowhere else.

type PresetName = "winter" | "summer";
type Preset = Pick<Conditions, "garage_temp_c" | "trail_temp_c" | "trail_elev_m">;

export interface ConditionsState {
  enabled: boolean;
  active: PresetName;
  garage_elev_m: number;
  presets: Record<PresetName, Preset>;
}

const LABELS: Record<PresetName, string> = { winter: "Winter pedal", summer: "Summer lift" };

const DEFAULT_STATE: ConditionsState = {
  enabled: false,
  active: "winter",
  garage_elev_m: 0,
  presets: {
    winter: { garage_temp_c: 15, trail_temp_c: 2, trail_elev_m: 300 },
    summer: { garage_temp_c: 22, trail_temp_c: 21, trail_elev_m: 1240 },
  },
};

const STORAGE_KEY = "suspensionlab.conditions";

export function loadConditions(): ConditionsState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return { ...DEFAULT_STATE, ...JSON.parse(raw) };
  } catch {
    // malformed or unavailable storage: start from the defaults
  }
  return DEFAULT_STATE;
}

export function saveConditions(s: ConditionsState): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
  } catch {
    // non-fatal: the panel still works for this session
  }
}

/** What goes to the API, or null when the panel is off. */
export function toRequest(s: ConditionsState): Conditions | null {
  return s.enabled ? { ...s.presets[s.active], garage_elev_m: s.garage_elev_m } : null;
}

// Imperial follows the mass toggle: lb also means °F and ft.
const FT_PER_M = 3.28084;
const toDisplayTemp = (c: number, imp: boolean) => imp ? c * 9 / 5 + 32 : c;
const fromDisplayTemp = (v: number, imp: boolean) => imp ? (v - 32) * 5 / 9 : v;
const toDisplayElev = (m: number, imp: boolean) => imp ? m * FT_PER_M : m;
const fromDisplayElev = (v: number, imp: boolean) => imp ? v / FT_PER_M : v;

export function ConditionsFields({ value, onChange, units }: {
  value: ConditionsState; onChange: (s: ConditionsState) => void; units: Units;
}) {
  const imp = units.mass === "lb";
  const tUnit = imp ? "°F" : "°C";
  const eUnit = imp ? "ft" : "m";
  const p = value.presets[value.active];
  const setPreset = (patch: Partial<Preset>) => onChange({
    ...value, presets: { ...value.presets, [value.active]: { ...p, ...patch } },
  });
  const temp = (c: number) => Math.round(toDisplayTemp(c, imp));
  const elev = (m: number) => Math.round(toDisplayElev(m, imp));
  // Floors in the display unit, like rider mass: -40 is the same in both.
  const tMin = -40;

  return (
    <div className="space-y-2">
      <label className="flex items-center gap-2 py-1.5 text-xs text-neutral-400">
        <input type="checkbox" className="h-4 w-4" checked={value.enabled}
          onChange={(e) => onChange({ ...value, enabled: e.target.checked })} />
        Correct for garage vs trail conditions
      </label>
      {value.enabled && (
        <>
          <div className="flex overflow-hidden rounded border border-neutral-700 text-xs">
            {(["winter", "summer"] as const).map((n) => (
              <button key={n} onClick={() => onChange({ ...value, active: n })}
                className={`flex-1 px-1 py-2 ${value.active === n
                  ? "bg-neutral-700 text-neutral-100"
                  : "text-neutral-400 hover:text-neutral-200"}`}>
                {LABELS[n]}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2">
            <NumberField label="Garage temp" unit={tUnit} min={tMin}
              value={temp(p.garage_temp_c)}
              onChange={(v) => setPreset({ garage_temp_c: fromDisplayTemp(v, imp) })} />
            <NumberField label="Trail temp" unit={tUnit} min={tMin}
              value={temp(p.trail_temp_c)}
              onChange={(v) => setPreset({ trail_temp_c: fromDisplayTemp(v, imp) })} />
            <NumberField label="Garage elevation" unit={eUnit} step={imp ? 100 : 50}
              value={elev(value.garage_elev_m)}
              onChange={(v) => onChange({ ...value, garage_elev_m: fromDisplayElev(v, imp) })} />
            <NumberField label="Trail elevation" unit={eUnit} step={imp ? 100 : 50}
              value={elev(p.trail_elev_m)}
              onChange={(v) => setPreset({ trail_elev_m: fromDisplayElev(v, imp) })} />
          </div>
          <p className="text-[11px] text-neutral-500">
            Garage elevation is shared by both presets. On a lift or shuttle
            day, use the middle of the descent for the trail.
          </p>
        </>
      )}
    </div>
  );
}
