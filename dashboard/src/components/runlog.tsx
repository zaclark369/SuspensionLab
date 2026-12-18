import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deleteRun, getRun, listRuns, setRunActual, uploadActivity,
  type ActualClicks, type DamperIn, type RunActual, type RunDetail,
  type SetupRequest,
} from "../api";
import { DamperFields } from "./DamperFields";

const TAG_OPTIONS = ["harsh", "wallowy", "balanced", "OTB-y"];

// Setup Lab: capture a feedback note + tags and persist the current setup.
export function SaveRunCard({ onSave, saving, savedId }: {
  onSave: (note: string, tags: string[]) => void;
  saving: boolean; savedId: string | null;
}) {
  const [note, setNote] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const toggle = (t: string) =>
    setTags((x) => (x.includes(t) ? x.filter((y) => y !== t) : [...x, t]));
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-sm font-semibold">Save to run log</div>
      <input value={note} onChange={(e) => setNote(e.target.value)}
        placeholder="feedback note (e.g. harsh up front on chatter)"
        className="w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-xs outline-none focus:border-sky-500" />
      <div className="mt-2 flex flex-wrap gap-1">
        {TAG_OPTIONS.map((t) => (
          <button key={t} onClick={() => toggle(t)}
            className={`rounded px-2 py-0.5 text-[11px] ${tags.includes(t)
              ? "bg-sky-600 text-white" : "bg-neutral-800 text-neutral-400"}`}>
            {t}
          </button>
        ))}
      </div>
      <button onClick={() => { onSave(note, tags); setNote(""); setTags([]); }}
        disabled={saving}
        className="mt-2 w-full rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white disabled:bg-neutral-700">
        {saving ? "Saving…" : "Send to run log"}
      </button>
      {savedId && <p className="mt-1 text-[11px] text-emerald-400">Saved.</p>}
    </div>
  );
}

export function RunLog() {
  const qc = useQueryClient();
  const { data: rows = [] } = useQuery({ queryKey: ["runs"], queryFn: listRuns });
  const [selected, setSelected] = useState<string[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const remove = (id: string, name: string) => {
    if (!confirm(`Delete the run on ${name || "this bike"}? Can't be undone.`)) return;
    setError(null);
    deleteRun(id)
      .then(() => {
        setSelected((s) => s.filter((x) => x !== id));
        setEditing((e) => (e === id ? null : e));
        qc.invalidateQueries({ queryKey: ["runs"] });
      })
      .catch((e: Error) => setError(e.message));
  };

  const toggle = (id: string) =>
    setSelected((s) => s.includes(id) ? s.filter((x) => x !== id)
      : s.length >= 2 ? [s[1], id] : [...s, id]);

  return (
    <div className="space-y-4">
      {selected.length === 2 && <Compare ids={selected as [string, string]} />}
      {editing && <ActualCard id={editing} onClose={() => setEditing(null)} />}

      <div className="overflow-x-auto rounded-lg border border-neutral-800 bg-neutral-900/50">
        <table className="w-full text-xs">
          <thead className="text-neutral-500">
            <tr className="border-b border-neutral-800">
              <th className="p-2 text-left font-normal">cmp</th>
              <th className="p-2 text-left font-normal">date</th>
              <th className="p-2 text-left font-normal">bike</th>
              <th className="p-2 text-right font-normal">fork / shock psi</th>
              <th className="p-2 text-right font-normal">bias μ / σ</th>
              <th className="p-2 text-left font-normal">tags</th>
              <th className="p-2 text-left font-normal">note</th>
              <th className="p-2"></th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr><td colSpan={8} className="p-3 text-neutral-500">
                No runs yet. A run is one saved setup plus how it felt: dial a
                setup in Setup Lab, hit “Send to run log”, then come back and
                record what you actually ended up running.</td></tr>
            )}
            {rows.map((r) => (
              <tr key={r.id} className="border-b border-neutral-800/50">
                <td className="p-2">
                  <label className="flex h-8 w-8 cursor-pointer items-center justify-center">
                    <input type="checkbox" checked={selected.includes(r.id)}
                      onChange={() => toggle(r.id)} className="h-4 w-4" />
                  </label>
                </td>
                <td className="p-2 whitespace-nowrap text-neutral-400">
                  {new Date(r.created_at * 1000)
                    .toLocaleString([], { dateStyle: "short", timeStyle: "short" })}</td>
                <td className="p-2">{r.bike_name || "—"}</td>
                <td className="p-2 text-right tabular-nums">
                  {fmt(r.front_psi)} / {fmt(r.rear_psi)}</td>
                <td className="p-2 text-right tabular-nums">
                  {r.bias_mean != null ? `${r.bias_mean.toFixed(2)} / ${r.bias_std?.toFixed(2)}` : "—"}</td>
                <td className="p-2">
                  <div className="flex flex-wrap gap-0.5">
                    {r.tags.map((t) => (
                      <span key={t} className="rounded bg-neutral-800 px-1 text-[10px] text-neutral-300">{t}</span>
                    ))}
                  </div>
                </td>
                <td className="p-2 max-w-[200px] truncate text-neutral-400" title={r.note}>{r.note}</td>
                <td className="p-2 text-right whitespace-nowrap">
                  <button onClick={() => setEditing(editing === r.id ? null : r.id)}
                    className="mr-1 inline-flex h-8 items-center rounded bg-neutral-800 px-2 text-[10px] text-neutral-300 hover:bg-neutral-700">
                    what I ran
                  </button>
                  <button onClick={() => remove(r.id, r.bike_name)}
                    aria-label="Delete run"
                    className="inline-flex h-8 w-8 items-center justify-center rounded align-middle text-neutral-600 hover:text-red-400">✕</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {error && <p className="text-[11px] text-red-400">{error}</p>}
      <p className="text-[11px] text-neutral-600">Tick two runs to compare them.</p>
    </div>
  );
}

const fmt = (v: number | null) => (v == null ? "—" : v.toFixed(0));

// Older runs stored a preset id string; newer ones an inline spec.
const damperLabel = (d: SetupRequest["fork_damper"]): string => {
  if (!d) return "—";
  if (typeof d === "string") return d;
  const clicks = [d.hsc, d.lsc, d.hsr, d.lsr].map((c) => c ?? "-").join("/");
  return `${d.name || "custom"} ${clicks}`;
};

const EMPTY_CLICKS: ActualClicks = {
  name: "", hsc: null, lsc: null, hsr: null, lsr: null,
};

const num = (v: string): number | null => (v === "" ? null : Number(v));

/**
 * What the rider actually dialed in, beside what was recommended.
 *
 * The delta between the two columns is the point of bracket testing — the
 * recommendation is a starting bracket, and this records where you ended up.
 * Prefilled from the recommendation so the common case is adjusting a couple
 * of numbers.
 *
 * Also where a head unit's activity lands: press lap when you change
 * something on the trail, upload the TCX here, and the lap table tells you
 * which part of the ride each change belongs to.
 */
function ActualCard({ id, onClose }: { id: string; onClose: () => void }) {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["run", id], queryFn: () => getRun(id) });
  const [draft, setDraft] = useState<RunActual | null>(null);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  if (!data) return null;

  // Start from what was already recorded, else from the recommendation.
  const rec = data.result?.setup;
  const actual: RunActual = draft ?? {
    front_psi: data.actual?.front_psi ?? rec?.front_pressure_psi ?? null,
    rear_psi: data.actual?.rear_psi ?? rec?.rear_pressure_psi ?? null,
    spacers_cc: data.actual?.spacers_cc ?? data.result?.volume_spacers_cc ?? null,
    fork_damper: data.actual?.fork_damper ?? EMPTY_CLICKS,
    shock_damper: data.actual?.shock_damper ?? EMPTY_CLICKS,
    note: data.actual?.note ?? "",
  };
  const set = (patch: Partial<RunActual>) => {
    setDraft({ ...actual, ...patch });
    setSaved(false);
  };

  const save = () => {
    setSaveError(null);
    setRunActual(id, actual)
      .then(() => {
        setSaved(true);
        setDraft(null);
        qc.invalidateQueries({ queryKey: ["run", id] });
      })
      .catch((e: Error) => setSaveError(e.message));
  };

  const upload = (file: File) => {
    setUploading(true);
    setUploadError(null);
    uploadActivity(id, file)
      .then(() => qc.invalidateQueries({ queryKey: ["run", id] }))
      .catch((e: Error) => setUploadError(e.message))
      .finally(() => setUploading(false));
  };

  const psiField = (label: string, key: "front_psi" | "rear_psi",
                    recommended: number | null | undefined) => (
    <label className="block">
      <span className="text-xs text-neutral-400">{label}</span>
      <input type="number" step="0.5" value={actual[key] ?? ""}
        onChange={(e) => set({ [key]: num(e.target.value) })}
        className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-xs tabular-nums outline-none focus:border-sky-500" />
      <span className="text-[10px] text-neutral-600">
        recommended {fmt(recommended ?? null)}
      </span>
    </label>
  );

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 flex items-center justify-between">
        <div className="min-w-0 break-words text-sm font-semibold">
          What I actually ran · {data.bike_name || "run"}
        </div>
        <button onClick={onClose} aria-label="Close"
          className="-mr-1 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded text-neutral-600 hover:text-neutral-300">✕</button>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {psiField("Fork psi", "front_psi", rec?.front_pressure_psi)}
        {psiField("Shock psi", "rear_psi", rec?.rear_pressure_psi)}
        <label className="block">
          <span className="text-xs text-neutral-400">Spacers (cc)</span>
          <input type="number" step="0.5" value={actual.spacers_cc ?? ""}
            onChange={(e) => set({ spacers_cc: num(e.target.value) })}
            className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-xs tabular-nums outline-none focus:border-sky-500" />
          <span className="text-[10px] text-neutral-600">
            recommended {fmt(data.result?.volume_spacers_cc ?? null)} cc
          </span>
        </label>
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <DamperFields label="Fork — where I left it"
          value={actual.fork_damper as DamperIn}
          hint="Clicks from fully closed. Blank = untouched."
          onChange={(d) => set({ fork_damper: d as ActualClicks })} />
        <DamperFields label="Shock — where I left it"
          value={actual.shock_damper as DamperIn}
          hint="Clicks from fully closed. Blank = untouched."
          onChange={(d) => set({ shock_damper: d as ActualClicks })} />
      </div>

      <input value={actual.note ?? ""}
        onChange={(e) => set({ note: e.target.value })}
        placeholder="what changed, and how it felt"
        className="mt-3 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-xs outline-none focus:border-sky-500" />

      <button onClick={save}
        className="mt-2 w-full rounded bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white">
        Save what I ran
      </button>
      {saved && <p className="mt-1 text-[11px] text-emerald-400">Saved.</p>}
      {saveError && <p className="mt-1 text-[11px] text-red-400">{saveError}</p>}

      <div className="mt-4 border-t border-neutral-800 pt-3">
        <div className="text-xs font-semibold text-neutral-300">
          Lap markers from the head unit
        </div>
        <p className="mt-0.5 text-[10px] text-neutral-600">
          Press lap when you change something on the trail, then export the
          activity from Garmin Connect as <strong>TCX</strong> — GPX has no lap
          element, so the presses aren't in it.
        </p>
        <input type="file" accept=".tcx" disabled={uploading}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) upload(f);
            e.target.value = "";     // let the same file be re-picked
          }}
          className="mt-2 block w-full text-[11px] text-neutral-400 file:mr-2 file:rounded file:border-0 file:bg-neutral-800 file:px-2 file:py-1 file:text-[11px] file:text-neutral-300" />
        {uploading && <p className="mt-1 text-[11px] text-neutral-500">Reading…</p>}
        {uploadError && (
          <p className="mt-1 text-[11px] text-red-400">{uploadError}</p>
        )}

        {data.laps.length > 0 && (
          <table className="mt-2 w-full text-xs">
            <thead className="text-neutral-500">
              <tr>
                <th className="py-1 text-left font-normal">lap</th>
                <th className="py-1 text-right font-normal">starts at</th>
                <th className="py-1 text-right font-normal">duration</th>
                <th className="py-1 text-right font-normal">distance</th>
              </tr>
            </thead>
            <tbody>
              {data.laps.map((lap) => (
                <tr key={lap.index} className="border-t border-neutral-800/50">
                  <td className="py-1">{lap.index}</td>
                  <td className="py-1 text-right tabular-nums">{clock(lap.offset_s)}</td>
                  <td className="py-1 text-right tabular-nums">{clock(lap.elapsed_s)}</td>
                  <td className="py-1 text-right tabular-nums">
                    {lap.distance_m == null ? "—"
                      : `${(lap.distance_m / 1000).toFixed(2)} km`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

const clock = (s: number | null) => {
  if (s == null) return "—";
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.round(s % 60)).padStart(2, "0")}`;
};

// Side-by-side compare of two runs, differing rows highlighted.
function Compare({ ids }: { ids: [string, string] }) {
  const a = useQuery({ queryKey: ["run", ids[0]], queryFn: () => getRun(ids[0]) });
  const b = useQuery({ queryKey: ["run", ids[1]], queryFn: () => getRun(ids[1]) });
  if (!a.data || !b.data) return null;

  const fields: { label: string; get: (r: RunDetail) => string }[] = [
    { label: "Rider mass", get: (r) => `${r.settings.rider?.mass_kg} kg` },
    { label: "Gradient", get: (r) => `${r.settings.gradient_pct}%` },
    { label: "Front sag", get: (r) => `${r.settings.front_sag_pct}%` },
    { label: "Rear sag", get: (r) => `${r.settings.rear_sag_pct}%` },
    { label: "Progression", get: (r) => {
      const p = r.settings.bike?.leverage?.progression_pct;
      // Comes off the leverage fit as a float, so 15 arrives as 15.000000000000005.
      return p == null ? "—" : `${+p.toFixed(1)}%`;
    } },
    { label: "Bias source", get: (r) => r.settings.measured_bias_mean != null
      ? `measured ${r.settings.measured_bias_mean.toFixed(3)}` : "neutral" },
    { label: "Conditions", get: (r) => {
      const c = r.settings.conditions;
      return c ? `${c.garage_temp_c.toFixed(0)}→${c.trail_temp_c.toFixed(0)} °C, `
        + `${Math.round(c.garage_elev_m)}→${Math.round(c.trail_elev_m)} m` : "—";
    } },
    { label: "Fork damper", get: (r) => damperLabel(r.settings.fork_damper) },
    { label: "Shock damper", get: (r) => damperLabel(r.settings.shock_damper) },
    { label: "→ Fork psi", get: (r) => fmt(r.result.setup?.front_pressure_psi ?? null) },
    { label: "→ Shock psi", get: (r) => fmt(r.result.setup?.rear_pressure_psi ?? null) },
    { label: "→ Spacers", get: (r) => `${r.result.volume_spacers_cc ?? 0} cc` },
    { label: "Bias μ / σ", get: (r) => r.bias_mean != null
      ? `${r.bias_mean.toFixed(3)} / ${r.bias_std?.toFixed(3)}` : "—" },
    { label: "Note", get: (r) => r.note || "—" },
    // What the rider actually ran. "→" rows above are the recommendation;
    // the gap between the two is what bracket testing is looking for.
    { label: "Ran · fork psi", get: (r) => fmt(r.actual?.front_psi ?? null) },
    { label: "Ran · shock psi", get: (r) => fmt(r.actual?.rear_psi ?? null) },
    { label: "Ran · fork clicks", get: (r) => damperLabel(r.actual?.fork_damper) },
    { label: "Ran · shock clicks", get: (r) => damperLabel(r.actual?.shock_damper) },
    { label: "Laps logged", get: (r) => String(r.laps?.length ?? 0) },
  ];

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-sm font-semibold">Compare · differences highlighted</div>
      {/* A note is free text, so break it anywhere rather than let one long
          word set the table's min-content width and blow out the page. */}
      <table className="w-full table-fixed text-xs [overflow-wrap:anywhere]">
        <tbody>
          {fields.map((f) => {
            const va = f.get(a.data!), vb = f.get(b.data!);
            const diff = va !== vb;
            return (
              <tr key={f.label} className={diff ? "bg-amber-500/10" : ""}>
                <td className="w-28 py-1 pr-2 align-top text-neutral-500">{f.label}</td>
                <td className={`py-1 pr-2 align-top tabular-nums ${diff ? "text-amber-300" : ""}`}>{va}</td>
                <td className={`py-1 align-top tabular-nums ${diff ? "text-amber-300" : ""}`}>{vb}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
