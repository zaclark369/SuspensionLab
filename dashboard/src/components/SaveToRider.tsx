import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { listRiders, setRiderBias, updateRider } from "../api";

const LABEL = {
  static: "baseline", forward: "full forward", back: "full back",
  dynamic: "measured",
} as const;

/**
 * Push a measurement onto a saved rider profile.
 *
 * Without this, measurements only ever landed on the transient Setup Lab
 * config, so a rider's bias stayed frozen at whatever was typed when they were
 * created — and cross-bike transfer then carried that stale assumption.
 *
 * `kind` picks which field is written:
 *   "static"  — two scales -> rider.neutral_bias (the baseline)
 *   "forward" / "back" — two scales at an extreme -> rider.forward_bias /
 *               back_bias, which calibrate the camera
 *   "dynamic" — a run's mean/σ -> rider.bias_mean / bias_std
 */
export function SaveToRider({ kind, bias, std, massKg }: {
  kind: "static" | "forward" | "back" | "dynamic";
  bias: number;
  std?: number;
  massKg?: number;
}) {
  const qc = useQueryClient();
  const { data: riders = [] } = useQuery({
    queryKey: ["riders"], queryFn: listRiders,
  });
  const [savedTo, setSavedTo] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);

  if (riders.length === 0) {
    return (
      <p className="mt-1 text-[10px] text-neutral-600">
        Add a rider in the Garage to save this measurement to their profile.
      </p>
    );
  }

  // A rejected save used to surface only as an unhandled promise in the
  // console, leaving the previous run's green "Saved to …" on screen.
  const save = async (id: string) => {
    const rider = riders.find((r) => r.id === id);
    setSavedTo(null);
    setFailed(null);
    try {
      if (kind === "static") {
        await updateRider(id, {
          neutral_bias: bias,
          ...(massKg != null ? { mass_kg: massKg } : {}),
        });
      } else if (kind === "forward") {
        await updateRider(id, { forward_bias: bias });
      } else if (kind === "back") {
        await updateRider(id, { back_bias: bias });
      } else {
        await setRiderBias(id, bias, std ?? 0);
      }
    } catch (e) {
      setFailed((e as Error).message);
      return;
    }
    qc.invalidateQueries({ queryKey: ["riders"] });
    setSavedTo(rider?.name ?? "rider");
  };

  return (
    <div className="mt-1">
      <select value="" onChange={(e) => e.target.value && save(e.target.value)}
        className="w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1.5 text-xs">
        <option value="">
          Save to a rider profile ({LABEL[kind]})…
        </option>
        {riders.map((r) => (
          <option key={r.id} value={r.id}>{r.name}</option>
        ))}
      </select>
      {savedTo && (
        <p className="mt-0.5 text-[10px] text-emerald-400">
          Saved to {savedTo} — it'll be used whenever you set up a bike for them.
        </p>
      )}
      {failed && (
        <p className="mt-0.5 text-[10px] text-red-400">Not saved: {failed}</p>
      )}
    </div>
  );
}
