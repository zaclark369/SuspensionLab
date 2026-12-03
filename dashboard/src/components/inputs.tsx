import { useEffect, useRef, useState } from "react";

export function NumberField({
  label, value, onChange, step = 1, unit, min = 0,
}: {
  label: string; value: number; onChange: (v: number) => void;
  step?: number; unit?: string; min?: number;
}) {
  return (
    <label className="block">
      <span className="text-xs text-neutral-400">{label}</span>
      <div className="mt-0.5 flex items-center gap-1">
        {/* Half-typed and out-of-range entries stay in the box and are simply
            not committed. The old `parseFloat(x) || 0` turned a backspaced
            field into a 0 kg rider and happily accepted -90. */}
        <input type="number" value={value} step={step} min={min}
          onChange={(e) => {
            const v = parseFloat(e.target.value);
            if (Number.isFinite(v) && v >= min) onChange(v);
          }}
          className="w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-2 text-sm tabular-nums outline-none focus:border-sky-500 sm:py-1" />
        {unit && <span className="text-xs text-neutral-500">{unit}</span>}
      </div>
    </label>
  );
}

/**
 * A text field whose contents are in whichever display unit is selected.
 *
 * The number has to move with the toggle. Leaving "215" on screen while the
 * label flips psi -> bar means the next submit sends 215 bar, which is the
 * unit mix-up that already corrupted a rider profile once.
 */
export function useUnitField<U extends string>(
  unit: U,
  toCanonical: (v: number, u: U) => number,
  fromCanonical: (v: number, u: U) => number,
  decimals = 1,
): [string, (v: string) => void] {
  const [value, setValue] = useState("");
  const prev = useRef(unit);
  useEffect(() => {
    const from = prev.current;
    if (from === unit) return;
    prev.current = unit;
    setValue((s) => {
      const n = parseFloat(s);
      return Number.isFinite(n)
        ? String(Number(fromCanonical(toCanonical(n, from), unit).toFixed(decimals)))
        : s;
    });
  }, [unit, toCanonical, fromCanonical, decimals]);
  return [value, setValue];
}

export function Select({
  label, value, options, onChange,
}: {
  label: string; value: string;
  options: { value: string; label: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <label className="block">
      <span className="text-xs text-neutral-400">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}
        className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-2 text-sm outline-none focus:border-sky-500 sm:py-1">
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </label>
  );
}

export function Slider({
  label, value, min, max, step = 1, unit, onChange,
}: {
  label: string; value: number; min: number; max: number; step?: number;
  unit?: string; onChange: (v: number) => void;
}) {
  return (
    <label className="block">
      <div className="flex justify-between text-xs text-neutral-400">
        <span>{label}</span>
        {/* Round: a transferred rider profile arrived as 15.000000000000005. */}
        <span className="tabular-nums text-neutral-300">
          {Number(value.toFixed(2))}{unit}
        </span>
      </div>
      {/* h-8 on phones: the bare track is a 16px drag target. */}
      <input type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="mt-1 h-8 w-full accent-sky-500 sm:h-4" />
    </label>
  );
}
