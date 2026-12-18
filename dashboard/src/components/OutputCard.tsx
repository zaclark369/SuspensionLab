import type { Recommendation } from "../api";
import { fmtPressure, pumpLine, sagWindowLine, type Units } from "../units";

export function OutputCard({
  rec, loading, error, units,
}: {
  rec?: Recommendation; loading: boolean; error?: string; units: Units;
}) {
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold">Recommended setup</h2>
        {loading && <span className="text-xs text-sky-400">updating…</span>}
      </div>

      {error && <p className="text-sm text-red-400">{error}</p>}
      {!rec && !error && (
        <p className="text-sm text-neutral-500">Adjust inputs to compute.</p>
      )}

      {rec && (
        <div className="space-y-3 text-sm">
          <Row label="Fork pressure"
            value={`${fmtPressure(rec.setup.front_pressure_psi, units.pressure)} ${units.pressure}`}
            sub={`sag ${rec.setup.front_sag_mm} mm`}
            range={sagWindowLine(rec, "front", units.pressure)}
            pump={pumpLine(rec, "front", units.pressure)} />
          {rec.setup.rear_pressure_psi != null ? (
            <Row label="Shock pressure"
              value={`${fmtPressure(rec.setup.rear_pressure_psi, units.pressure)} ${units.pressure}`}
              sub={`sag ${rec.setup.rear_sag_mm} mm wheel / ${rec.setup.rear_shock_stroke_at_sag_mm} mm stroke`}
              range={sagWindowLine(rec, "rear", units.pressure)}
              pump={pumpLine(rec, "rear", units.pressure)} />
          ) : (
            <Row label="Coil rate" value={rec.setup.rear_coil_lbin != null
              ? `${rec.setup.rear_coil_lbin} lb/in` : "—"}
              range={sagWindowLine(rec, "rear", units.pressure)} />
          )}
          <Row label="Volume spacers"
            value={rec.shock_tokens
              ? `${rec.shock_tokens.count} × ${rec.shock_tokens.token_cc}cc`
              : `${rec.volume_spacers_cc} cc`}
            sub={rec.shock_tokens
              ? `${rec.shock_tokens.cc} cc total${rec.shock_tokens.max_tokens != null
                  ? ` · max ${rec.shock_tokens.max_tokens}` : ""}`
              : undefined} />
          <Row label="Wheel loads on the descent (F/R)"
            value={`${Math.round(rec.setup.front_load_n)} / ${Math.round(rec.setup.rear_load_n)} N`} />

          <div>
            <div className="mb-1 text-xs font-medium text-neutral-400">
              {rec.damper_clicks ? "Damper clicks (from closed)"
                : "Damper (fraction open from closed)"}
            </div>
            {rec.damper_clicks ? (
              <div className="space-y-0.5 text-xs">
                {Object.entries(rec.damper_clicks).map(([k, v]) => {
                  // "fork_lsr" -> "Fork LSR"; "11/18 from closed (blended: …)"
                  // -> the setting, with the note on its own line.
                  const [end, circuit] = k.split("_");
                  const [, setting, note] = v.match(/^(.*?)\s*(?:\((.+)\))?$/) ?? [, v];
                  return (
                    <div key={k} className="flex justify-between gap-2">
                      <span className="text-neutral-500">
                        {end[0].toUpperCase() + end.slice(1)} {circuit?.toUpperCase()}
                      </span>
                      <span className="text-right tabular-nums">
                        {setting}
                        {note && <span className="block text-[11px] text-neutral-500">{note}</span>}
                      </span>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs">
                {Object.entries(rec.dampers).map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <span className="text-neutral-500">{k}</span>
                    <span className="tabular-nums">{(v as number).toFixed(2)}</span>
                  </div>
                ))}
              </div>
            )}
            <p className="mt-1 text-[11px] text-neutral-600">
              Clicks are starting brackets, not settings. Ride it, then log
              what you felt.
            </p>
          </div>

          <div>
            <div className="mb-1 text-xs font-medium text-neutral-400">Rationale</div>
            <ul className="list-disc space-y-0.5 pl-4 text-xs text-neutral-400">
              {rec.rationale.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ label, value, sub, range, pump }: {
  label: string; value: string; sub?: string; range?: string; pump?: string;
}) {
  return (
    <div className="flex items-baseline justify-between border-b border-neutral-800/60 pb-1">
      <span className="text-neutral-400">{label}</span>
      <span className="text-right">
        <span className="font-medium tabular-nums">{value}</span>
        {sub && <span className="block text-[11px] text-neutral-500">{sub}</span>}
        {range && <span className="block text-[11px] text-sky-300">{range}</span>}
        {pump && <span className="block text-[11px] text-amber-300">{pump}</span>}
      </span>
    </div>
  );
}

export function LoadSplitBar({ front, rear }: { front: number; rear: number }) {
  const total = front + rear || 1;
  const frontPct = (front / total) * 100;
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-1 flex justify-between text-xs text-neutral-400">
        <span>Front {frontPct.toFixed(0)}%</span>
        <span>F/R load split</span>
        <span>Rear {(100 - frontPct).toFixed(0)}%</span>
      </div>
      <div className="flex h-3 overflow-hidden rounded">
        <div className="bg-sky-500" style={{ width: `${frontPct}%` }} />
        <div className="bg-emerald-500" style={{ width: `${100 - frontPct}%` }} />
      </div>
    </div>
  );
}
