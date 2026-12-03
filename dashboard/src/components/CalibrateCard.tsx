import { useMutation } from "@tanstack/react-query";
import { calibrate, type CalibrationResult, type SetupRequest } from "../api";
import { displayToPsi, psiToDisplay, fmtPressure, type Units } from "../units";
import { useUnitField } from "./inputs";

// Turn a pressure you know works into a corrected piston area. The preset
// piston areas are reverse-fitted estimates and are the biggest source of
// error in the pressure output — this is how you replace a guess with data.
export function CalibrateCard({ req, onApply, units }: {
  req: SetupRequest;
  onApply: (patch: { fork?: number; shock?: number }) => void;
  units: Units;
}) {
  // Entry is in the chosen unit; the API always takes psi. The hook converts
  // whatever is already typed when the toggle flips, so a 215 psi entry does
  // not silently become 215 bar.
  const [forkPsi, setForkPsi] = useUnitField(units.pressure, displayToPsi, psiToDisplay, 2);
  const [shockPsi, setShockPsi] = useUnitField(units.pressure, displayToPsi, psiToDisplay, 2);

  const toPsi = (v: string) =>
    parseFloat(v) > 0 ? displayToPsi(parseFloat(v), units.pressure) : null;
  const ok = parseFloat(forkPsi) > 0 || parseFloat(shockPsi) > 0;

  const mut = useMutation({
    mutationFn: () => calibrate({
      ...req,
      fork_psi: toPsi(forkPsi),
      shock_psi: toPsi(shockPsi),
    }),
  });

  const res = mut.data;
  const applicable = {
    ...(res?.fork?.calibrated_area_mm2 ? { fork: res.fork.calibrated_area_mm2 } : {}),
    ...(res?.shock?.calibrated_area_mm2 ? { shock: res.shock.calibrated_area_mm2 } : {}),
  };

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="text-sm font-semibold">Calibrate to a known pressure</div>
      <p className="mt-0.5 text-[11px] text-neutral-500">
        Enter a pressure that gives you good sag on this bike. Fits the piston
        area so the model matches reality.
      </p>
      <div className="mt-2 flex gap-2">
        <PsiInput label={`Fork ${units.pressure}`} value={forkPsi} onChange={setForkPsi} />
        <PsiInput label={`Shock ${units.pressure}`} value={shockPsi} onChange={setShockPsi} />
      </div>
      <button
        onClick={() => mut.mutate()}
        disabled={mut.isPending || !ok}
        className="mt-2 w-full rounded bg-sky-600 px-3 py-1.5 text-sm font-medium text-white disabled:bg-neutral-700">
        {mut.isPending ? "Fitting…" : "Calibrate"}
      </button>

      {mut.error && (
        <p className="mt-1 text-[11px] text-red-400">{String((mut.error as Error).message)}</p>
      )}

      {res && (
        <div className="mt-2 space-y-1">
          {(["fork", "shock"] as const).map((end) =>
            res[end] ? <Row key={end} end={end} r={res[end]!} units={units} /> : null)}
          {Object.keys(applicable).length > 0 && (
            <button onClick={() => { onApply(applicable); mut.reset(); }}
              className="mt-1 w-full rounded bg-emerald-600 px-3 py-1 text-xs font-medium text-white">
              Apply to this setup
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function Row({ end, r, units }: {
  end: string; r: CalibrationResult; units: Units;
}) {
  if (r.error) {
    return <p className="text-[11px] text-red-400">{end}: {r.error}</p>;
  }
  return (
    <div className="rounded border border-neutral-800 px-2 py-1 text-[11px]">
      <div className="flex justify-between">
        <span className="text-neutral-400 capitalize">{end}</span>
        <span className="tabular-nums">
          model {fmtPressure(r.pressure_before_psi ?? null, units.pressure)} → your{" "}
          {fmtPressure(r.known_pressure_psi ?? null, units.pressure)} {units.pressure}
        </span>
      </div>
      <div className="flex justify-between text-neutral-300">
        <span>piston area</span>
        <span className="tabular-nums">
          {r.current_area_mm2} → <b>{r.calibrated_area_mm2}</b> mm²
          <span className="ml-1 text-neutral-500">({r.area_change_pct! > 0 ? "+" : ""}{r.area_change_pct}%)</span>
        </span>
      </div>
    </div>
  );
}

function PsiInput({ label, value, onChange }: {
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
