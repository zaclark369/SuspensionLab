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
