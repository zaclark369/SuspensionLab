import type { Recommendation, SetupRequest } from "../api";
import { fmtMass, fmtPressure, pumpLine, sagWindowLine, type Units } from "../units";

// Trackside: the numbers you need standing next to the bike at the top of a
// run. Read-only, big type, no controls to fat-finger with gloves on.
export function Trackside({ req, rec, units }: {
  req: SetupRequest; rec?: Recommendation; units: Units;
}) {
  if (!rec) return <p className="text-sm text-neutral-500">Calculating…</p>;

  const clicks = rec.damper_clicks ?? {};
  const fork = Object.entries(clicks).filter(([k]) => k.startsWith("fork_"));
  const shock = Object.entries(clicks).filter(([k]) => k.startsWith("shock_"));

  return (
    <div className="mx-auto max-w-md space-y-3">
      <div className="text-center text-xs text-neutral-400">
        {req.bike.name} · {req.rider.name} · {fmtMass(req.rider.mass_kg, units.mass)} {units.mass}
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Big label="Fork" value={fmtPressure(rec.setup.front_pressure_psi, units.pressure)}
          unit={units.pressure} sub={`${Math.round(rec.setup.front_sag_mm)} mm sag`}
          range={sagWindowLine(rec, "front", units.pressure)}
          pump={pumpLine(rec, "front", units.pressure)} />
        {rec.setup.rear_pressure_psi != null ? (
          <Big label="Shock" value={fmtPressure(rec.setup.rear_pressure_psi, units.pressure)}
            unit={units.pressure} sub={`${Math.round(rec.setup.rear_sag_mm)} mm sag`}
            range={sagWindowLine(rec, "rear", units.pressure)}
            pump={pumpLine(rec, "rear", units.pressure)} />
        ) : (
          <Big label="Coil" value={rec.setup.rear_coil_lbin?.toString() ?? "—"}
            unit="lb/in" sub={`${Math.round(rec.setup.rear_sag_mm)} mm sag`}
            range={sagWindowLine(rec, "rear", units.pressure)} />
        )}
      </div>

      {rec.volume_spacers_cc > 0 && (
        <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 px-4 py-2 text-center">
          <span className="text-sm text-neutral-400">Volume spacers </span>
          <span className="text-lg font-semibold tabular-nums">{rec.volume_spacers_cc} cc</span>
        </div>
      )}

      {(fork.length > 0 || shock.length > 0) && (
        <div className="grid grid-cols-2 gap-3">
          <ClickList title="Fork" rows={fork} />
          <ClickList title="Shock" rows={shock} />
        </div>
      )}

      <p className="text-center text-xs text-neutral-400">
        Clicks counted from fully closed. Starting brackets, not gospel —
        ride it, then log what you felt.
      </p>
    </div>
  );
}

function Big({ label, value, unit, sub, range, pump }: {
  label: string; value: string | null; unit: string; sub?: string; range?: string;
  pump?: string;
}) {
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4 text-center">
      <div className="text-xs uppercase tracking-wide text-neutral-400">{label}</div>
      <div className="mt-1 text-4xl font-semibold tabular-nums">
        {value ?? "—"}
      </div>
      <div className="text-xs text-neutral-400">{unit}</div>
      {sub && <div className="mt-1 text-xs text-neutral-400">{sub}</div>}
      {range && <div className="mt-1 text-xs text-sky-300">{range}</div>}
      {pump && <div className="mt-1 text-xs text-amber-300">{pump}</div>}
    </div>
  );
}

function ClickList({ title, rows }: { title: string; rows: [string, string][] }) {
  if (rows.length === 0) return null;
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-1 text-xs uppercase tracking-wide text-neutral-400">{title}</div>
      <div className="space-y-1">
        {rows.map(([k, v]) => {
          // Backend format: "9/15 from closed" plus an optional
          // "  (blended: no HSC adjuster)" tail.
          const note = v.match(/\((.+)\)/)?.[1];
          return (
            <div key={k}>
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-xs text-neutral-400">
                  {k.replace(/^(fork|shock)_/, "").toUpperCase()}
                </span>
                <span className="text-lg font-semibold tabular-nums">
                  {v.split(" ")[0]}
                </span>
              </div>
              {note && <div className="text-xs text-neutral-400">{note}</div>}
            </div>
          );
        })}
      </div>
    </div>
  );
}
