import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { measureScales, type BikeIn, type RiderIn } from "../api";
import { displayToKg, kgToDisplay, fmtMass, type Units } from "../units";
import { useUnitField } from "./inputs";
import { SaveToRider } from "./SaveToRider";

export type ScalesPosition = "attack" | "forward" | "back";

// What each position feeds, and what the model assumes until it's weighed.
const POSITIONS: { key: ScalesPosition; label: string; assumed: number }[] = [
  { key: "attack", label: "Attack", assumed: 0.42 },
  { key: "forward", label: "Full forward", assumed: 0.55 },
  { key: "back", label: "Full back", assumed: 0.25 },
];

// Two scales, one under each wheel = a direct measurement of bias. Attack
// stance sets rider.neutral_bias, the baseline the springs are solved on.
// The two extremes calibrate the camera, replacing its assumed range.
export function ScalesCard({ bike, rider, onMeasured, units }: {
  bike: BikeIn;
  rider: RiderIn;
  onMeasured: (position: ScalesPosition, bias: number, riderMassKg: number) => void;
  units: Units;
}) {
  const [position, setPosition] = useState<ScalesPosition>("attack");
  const current = position === "attack" ? rider.neutral_bias
    : position === "forward" ? rider.forward_bias : rider.back_bias;
  const currentBias = current ?? POSITIONS.find((p) => p.key === position)!.assumed;
  // Entered in the selected unit; the hook converts both boxes when it changes.
  const [front, setFront] = useUnitField(units.mass, displayToKg, kgToDisplay);
  const [rear, setRear] = useUnitField(units.mass, displayToKg, kgToDisplay);
  const ok = parseFloat(front) > 0 && parseFloat(rear) > 0;

  const mut = useMutation({
    mutationFn: () => measureScales({
      bike,
      front_kg: displayToKg(parseFloat(front), units.mass),
      rear_kg: displayToKg(parseFloat(rear), units.mass),
    }),
  });

  const r = mut.data;
  const delta = r ? r.bias - currentBias : 0;
  // An extreme can legitimately sit outside the usual 0.25-0.60 band, so the
  // "check the scales aren't swapped" warning only applies to attack stance.
  const warnings = r?.warnings.filter((w) =>
    position === "attack" || !w.includes("swapped")) ?? [];

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="text-sm font-semibold">Measure bias with scales</div>
      <p className="mt-0.5 text-[11px] text-neutral-400">
        One scale under each wheel, level ground. Attack stance sets your
        springs; your furthest forward and back calibrate the camera.
      </p>
      <div className="mt-2 flex overflow-hidden rounded border border-neutral-700 text-xs">
        {POSITIONS.map((p) => (
          <button key={p.key} onClick={() => { setPosition(p.key); mut.reset(); }}
            className={`flex-1 px-1 py-2 ${position === p.key
              ? "bg-neutral-700 text-neutral-100"
              : "text-neutral-400 hover:text-neutral-200"}`}>
            {p.label}
          </button>
        ))}
      </div>
      <div className="mt-2 flex gap-2">
        <Field label={`Front ${units.mass}`} value={front} onChange={setFront} />
        <Field label={`Rear ${units.mass}`} value={rear} onChange={setRear} />
      </div>
      <button onClick={() => mut.mutate()}
        disabled={mut.isPending || !ok}
        className="mt-2 w-full rounded bg-sky-600 px-3 py-1.5 text-sm font-medium text-white disabled:bg-neutral-700">
        {mut.isPending ? "Measuring…" : "Measure"}
      </button>

      {mut.error && (
        <p className="mt-1 text-[11px] text-red-400">
          {String((mut.error as Error).message)}
        </p>
      )}

      {r && (
        <div className="mt-2 space-y-1 text-[11px]">
          <div className="flex justify-between">
            <span className="text-neutral-400">measured bias</span>
            <span className="tabular-nums">
              <b>{r.bias.toFixed(3)}</b>
              <span className="ml-1 text-neutral-500">
                ({current == null ? "assumed" : "was"} {currentBias.toFixed(2)}, {delta > 0 ? "+" : ""}{delta.toFixed(3)})
              </span>
            </span>
          </div>
          <div className="flex justify-between text-neutral-500">
            <span>front / rider</span>
            <span className="tabular-nums">
              {(r.front_fraction * 100).toFixed(0)}% · {fmtMass(r.rider_mass_kg, units.mass)} {units.mass}
            </span>
          </div>
          {warnings.map((w, i) => (
            <p key={i} className="rounded border-l-2 border-amber-600 bg-amber-950/30 px-2 py-1 text-[10px] text-amber-200">
              {w}
            </p>
          ))}
          <button
            onClick={() => onMeasured(position, r.bias, r.rider_mass_kg)}
            className="mt-1 w-full rounded bg-emerald-600 px-3 py-1 text-xs font-medium text-white">
            Use in this setup
          </button>
          {/* Also persist it, or the measurement dies with this config. Hidden
              when the reading looks wrong — don't make it easy to write
              nonsense into a profile that drives every recommendation. */}
          {warnings.length ? (
            <p className="text-[10px] text-neutral-600">
              Fix the warning above before saving this to a rider profile.
            </p>
          ) : (
            <SaveToRider kind={position === "attack" ? "static" : position}
              bias={r.bias} massKg={r.rider_mass_kg} />
          )}
        </div>
      )}
    </div>
  );
}

function Field({ label, value, onChange }: {
  label: string; value: string; onChange: (v: string) => void;
}) {
  return (
    <label className="flex-1">
      <span className="text-xs text-neutral-400">{label}</span>
      <input type="number" min={0} value={value} placeholder="—"
        onChange={(e) => onChange(e.target.value)}
        className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-2 text-sm tabular-nums outline-none focus:border-sky-500 sm:py-1" />
    </label>
  );
}
