import type { AirIn, CoilIn } from "../api";

// [key, short label, step, blank allowed]. Piston area and chamber volume are
// required by the API — sending null for either is a 422, and the dashboard
// showed the last good numbers as if nothing had happened.
const FIELDS = [
  ["piston_area_mm2", "Piston mm²", 1, false],
  ["chamber_volume_cc", "Chamber cc", 1, false],
  ["token_cc", "Token cc", 0.25, true],
  ["max_tokens", "Max tokens", 1, true],
] as const;

/**
 * Air-spring parameters, entered rather than looked up.
 *
 * Piston area and chamber volume are the two numbers a shipped preset can only
 * guess at — they vary per unit and aren't published. Enter them if you know
 * them, or leave the estimate and use the Calibrate card, which fits piston
 * area to a pressure you know works.
 *
 * Coil rears have none of this, so the caller passes null and we render nothing.
 */
export function SpringFields({ label, value, onChange }: {
  label: string;
  value: AirIn | CoilIn;
  onChange: (patch: Partial<AirIn>) => void;
}) {
  if (!("piston_area_mm2" in value)) return null;   // coil: nothing to set
  const air = value;

  return (
    <div>
      <span className="text-xs text-neutral-400">{label}</span>
      <div className="mt-0.5 grid grid-cols-2 gap-1">
        {FIELDS.map(([key, short, step, nullable]) => (
          <label key={key} className="block">
            <span className="text-[10px] text-neutral-500">{short}</span>
            <input type="number" step={step} min={0} value={air[key] ?? ""} placeholder="—"
              onChange={(e) => {
                const raw = e.target.value;
                if (raw === "") {
                  if (nullable) onChange({ [key]: null });
                  return;              // required: keep the last good value
                }
                const v = Number(raw);
                // A zero or negative piston area is not a smaller fork, it's
                // a divide-by-zero the solver answers with its 700 psi cap.
                if (Number.isFinite(v) && v > 0) onChange({ [key]: v });
              }}
              className="w-full rounded border border-neutral-700 bg-neutral-800 px-1 py-2 text-xs tabular-nums outline-none focus:border-sky-500 sm:py-0.5" />
          </label>
        ))}
      </div>
    </div>
  );
}
