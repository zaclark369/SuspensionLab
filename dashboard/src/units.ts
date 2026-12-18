import type { Recommendation, SagWindowEnd } from "./api";

// Display/entry units only. Everything crossing the API stays canonical
// (kg, psi) so the physics and stored configs never depend on a UI setting.

export type MassUnit = "kg" | "lb";
export type PressureUnit = "psi" | "bar";

export interface Units {
  mass: MassUnit;
  pressure: PressureUnit;
}

export const DEFAULT_UNITS: Units = { mass: "kg", pressure: "psi" };

const LB_PER_KG = 2.2046226218;
const PSI_PER_BAR = 14.503773773;

export const kgToDisplay = (kg: number, u: MassUnit) =>
  u === "lb" ? kg * LB_PER_KG : kg;
export const displayToKg = (v: number, u: MassUnit) =>
  u === "lb" ? v / LB_PER_KG : v;

export const psiToDisplay = (psi: number, u: PressureUnit) =>
  u === "bar" ? psi / PSI_PER_BAR : psi;
export const displayToPsi = (v: number, u: PressureUnit) =>
  u === "bar" ? v * PSI_PER_BAR : v;

/** Sensible precision per unit — bar needs a decimal, psi doesn't. */
/**
 * "25–35% sag: 750–525 lb/in", the spring at each end of the sag window, firm
 * end first. Undefined when no window was requested.
 */
export function sagWindowLine(
  rec: Recommendation, end: "front" | "rear", pressure: PressureUnit,
): string | undefined {
  const w = rec.sag_window;
  if (!w) return undefined;
  const pct = (e: SagWindowEnd) => end === "front" ? e.front_sag_pct : e.rear_sag_pct;
  const coil = end === "rear" && w.firmer.rear_pressure_psi == null;
  const val = (e: SagWindowEnd) => coil ? `${e.rear_coil_lbin}`
    : fmtPressure(end === "front" ? e.front_pressure_psi : e.rear_pressure_psi, pressure);
  return `${pct(w.firmer)}–${pct(w.softer)}% sag: ${val(w.firmer)}–${val(w.softer)} `
    + (coil ? "lb/in" : pressure);
}

/** "Pump 82.1 psi in the garage", when conditions were sent. */
export function pumpLine(
  rec: Recommendation, end: "front" | "rear", pressure: PressureUnit,
): string | undefined {
  const psi = end === "front" ? rec.garage?.front_pressure_psi : rec.garage?.rear_pressure_psi;
  return psi == null ? undefined : `Pump ${fmtPressure(psi, pressure)} ${pressure} in the garage`;
}

export const fmtPressure = (psi: number | null, u: PressureUnit): string => {
  if (psi == null) return "—";
  const v = psiToDisplay(psi, u);
  return u === "bar" ? v.toFixed(2) : v.toFixed(1);
};

export const fmtMass = (kg: number, u: MassUnit): string =>
  kgToDisplay(kg, u).toFixed(u === "lb" ? 0 : 1);

const STORAGE_KEY = "suspensionlab.units";

export function loadUnits(): Units {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return { ...DEFAULT_UNITS, ...JSON.parse(raw) };
  } catch {
    // ignore malformed/unavailable storage and fall back to defaults
  }
  return DEFAULT_UNITS;
}

export function saveUnits(u: Units): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(u));
  } catch {
    // non-fatal: the toggle still works for this session
  }
}
