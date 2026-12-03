import type { Recommendation, SetupRequest } from "../api";
import { fmtMass, fmtPressure, type Units } from "../units";

const ISSUE_FORM =
  "https://github.com/zaclark369/SuspensionLab/issues/new?template=share-a-setup.yml";

const N_PER_MM_TO_LBIN = 1 / 0.175127;

/**
 * Opens the repo's "Share a setup" issue form with this setup filled in.
 * GitHub prefills issue-form fields from query parameters named after each
 * field's id, so nothing is sent anywhere until the rider submits it.
 */
export function ShareSetup({ req, rec, units }: {
  req: SetupRequest; rec?: Recommendation; units: Units;
}) {
  const s = req.shock_spring;
  const shock = "rate_n_per_mm" in s
    ? `${Math.round(s.rate_n_per_mm * N_PER_MM_TO_LBIN)} lb/in coil`
    : `${s.pressure_psi} psi`;
  const damper = (d: SetupRequest["fork_damper"]) =>
    d && typeof d !== "string" && d.name ? `${d.name}, ` : "";

  // The model's answer rides along, so every submission is a ready-made test.
  const model = rec && [
    `SuspensionLab said: fork ${fmtPressure(rec.setup.front_pressure_psi, "psi")} psi`,
    rec.setup.rear_coil_lbin != null
      ? `coil ${rec.setup.rear_coil_lbin} lb/in`
      : `shock ${fmtPressure(rec.setup.rear_pressure_psi, "psi")} psi`,
  ].join(", ") + ".";

  const params = new URLSearchParams({
    title: `Setup: ${req.bike.name}`,
    bike: req.bike.name,
    weight: `${fmtMass(req.rider.mass_kg, units.mass)} ${units.mass}`,
    shock: `${damper(req.shock_damper)}${shock}`,
    fork: `${damper(req.fork_damper)}${req.fork_spring.pressure_psi} psi`,
    sag: `${req.rear_sag_pct}% rear, ${req.front_sag_pct}% front`,
    notes: model ?? "",
  });

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <a href={`${ISSUE_FORM}&${params}`} target="_blank" rel="noreferrer"
        className="block rounded bg-neutral-800 px-3 py-2 text-center text-xs font-medium text-neutral-100 hover:bg-neutral-700">
        Share this setup
      </a>
      <p className="mt-1.5 text-[11px] text-neutral-400">
        Opens a GitHub issue with your bike, weight, springs and sag filled in,
        plus what the model said. Check it says what you actually run; nothing
        is sent until you submit it.
      </p>
    </div>
  );
}
