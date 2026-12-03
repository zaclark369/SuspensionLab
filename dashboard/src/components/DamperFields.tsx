import type { DamperIn } from "../api";

const CIRCUITS = [
  ["hsc", "HSC"], ["lsc", "LSC"], ["hsr", "HSR"], ["lsr", "Reb"],
] as const;

const EMPTY: DamperIn = { name: "", hsc: null, lsc: null, hsr: null, lsr: null };

/**
 * Click counts entered from the rider's own damper.
 *
 * Counts vary by model year, so a shipped table is a guess — counting them
 * fully-closed to open on the actual unit is the only reliable source. Blank
 * means that circuit has no external adjuster, which the engine already
 * handles by blending into the one that exists.
 */
export function DamperFields({ label, value, onChange, hint }: {
  label: string;
  value: DamperIn | string | null | undefined;
  onChange: (d: DamperIn) => void;
  // The run log reuses these fields for a different quantity — which click
  // the adjuster is *on*, rather than how many it has — so it overrides this.
  hint?: string;
}) {
  // A saved config may still hold a preset id; start from blank if so.
  const d: DamperIn = value && typeof value === "object" ? value : EMPTY;
  const set = (k: keyof DamperIn, v: string) => {
    if (k === "name") return onChange({ ...d, name: v });
    if (v === "") return onChange({ ...d, [k]: null });   // no such adjuster
    // A negative count came straight back out as "turn it to -3 of -5".
    const n = Number(v);
    if (Number.isFinite(n) && n >= 0) onChange({ ...d, [k]: n });
  };

  return (
    <div>
      <span className="text-xs text-neutral-400">{label}</span>
      <input value={d.name} placeholder="damper name"
        onChange={(e) => set("name", e.target.value)}
        className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-2 text-xs outline-none focus:border-sky-500 sm:py-1" />
      <div className="mt-1 grid grid-cols-4 gap-1">
        {CIRCUITS.map(([k, short]) => (
          <label key={k} className="block">
            <span className="text-[10px] text-neutral-500">{short}</span>
            <input type="number" min={0} value={d[k] ?? ""} placeholder="—"
              onChange={(e) => set(k, e.target.value)}
              className="w-full rounded border border-neutral-700 bg-neutral-800 px-1 py-2 text-xs tabular-nums outline-none focus:border-sky-500 sm:py-0.5" />
          </label>
        ))}
      </div>
      <p className="mt-0.5 text-[10px] text-neutral-600">
        {hint ?? "Clicks fully closed → open. Blank = no adjuster."}
      </p>
    </div>
  );
}
