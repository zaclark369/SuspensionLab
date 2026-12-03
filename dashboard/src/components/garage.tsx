import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  deleteBike, deleteRider, getBike, listBikeLibrary, listBikes, listRiders,
  saveRider, transferToBike, updateRider,
  type BikeLibraryEntry, type RiderIn, type RiderProfile, type SetupRequest,
} from "../api";
import { defaultSetup } from "../defaults";
import { displayToKg, fmtMass, type Units } from "../units";

// Every call here used to be a bare .then(), so an API failure vanished into
// an unhandled rejection and the UI just sat there. ponytail: alert is blunt
// but unmissable; swap for a toast if the app grows one.
const oops = (e: unknown) => alert(`Garage: that didn't work.\n\n${e}`);

// Small "save current setup as a bike" control for the Setup Lab column.
export function SaveBikeCard({ onSave, saving }: {
  onSave: (name: string) => void; saving: boolean;
}) {
  const [name, setName] = useState("");
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-sm font-semibold">Save bike to garage</div>
      <div className="flex gap-2">
        <input value={name} onChange={(e) => setName(e.target.value)}
          placeholder="bike name"
          className="flex-1 rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-xs outline-none focus:border-sky-500" />
        <button onClick={() => { if (name.trim()) { onSave(name.trim()); setName(""); } }}
          disabled={saving || !name.trim()}
          className="rounded bg-sky-600 px-3 py-1 text-xs font-medium text-white disabled:bg-neutral-700">
          Save
        </button>
      </div>
    </div>
  );
}

/**
 * Garage: saved riders and bikes, and the link between them.
 *
 * The two nouns are deliberately separate — a rider profile (mass + how you
 * sit on the bike) can be applied to ANY bike, which is the cross-bike
 * transfer. Setup Lab is the bike editor; this tab is the shelf.
 */
export function Garage({ onLoad, onNewBike, currentRider, units }: {
  onLoad: (config: SetupRequest, bikeId?: string) => void;
  onNewBike: () => void;
  currentRider: RiderIn;
  units: Units;
}) {
  const { data: bikes = [], refetch: refetchBikes } = useQuery({
    queryKey: ["bikes"], queryFn: listBikes,
  });
  const { data: riders = [], refetch: refetchRiders } = useQuery({
    queryKey: ["riders"], queryFn: listRiders,
  });
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);

  const load = (id: string) =>
    getBike(id).then((b) => onLoad(b.config, id)).catch(oops);
  const transfer = (riderId: string, bikeId: string) =>
    transferToBike(riderId, bikeId)
      .then((r) => onLoad(r.config, bikeId)).catch(oops);

  return (
    <div className="space-y-8">
      <p className="rounded border-l-2 border-neutral-700 bg-neutral-900/60 px-3 py-1.5 text-[11px] text-neutral-400">
        Saved <b>locally</b> to this machine (<code>.data/</code>, not in git).
        The annotated YAML files in <code>examples/</code> are the source of
        truth for the researched bikes — <code>suspensionlab garage-add</code>{" "}
        reloads them, and <code>garage-export</code> backs up anything you
        create here.
      </p>

      <section className="space-y-3">
        <Header title="Riders" action="+ Add rider"
          onAction={() => setAdding((v) => !v)} actionActive={adding} />

        {adding && (
          <AddRiderForm units={units} prefill={currentRider}
            onCancel={() => setAdding(false)}
            onSaved={() => { setAdding(false); refetchRiders(); }} />
        )}

        {riders.length === 0 && !adding && (
          <Empty>
            No riders yet. <b>+ Add rider</b> to create one — then analyse a run
            (or use the scales) to attach a measured bias to them.
          </Empty>
        )}

        <Cards>
          {riders.map((r) => (
            <Card key={r.id} title={r.name}
              onDelete={() => deleteRider(r.id).then(() => refetchRiders()).catch(oops)}>
              {editing === r.id ? (
                <EditRiderForm rider={r} units={units}
                  onCancel={() => setEditing(null)}
                  onSaved={() => { setEditing(null); refetchRiders(); }} />
              ) : (
                <div className="text-[11px] text-neutral-500">
                  <div>
                    {fmtMass(r.mass_kg, units.mass)} {units.mass}{" "}
                    {/* px/py so the phone tap target clears 32px */}
                    <button onClick={() => setEditing(r.id)}
                      className="ml-1 inline-block px-2 py-2 text-sky-400 hover:text-sky-300">edit</button>
                  </div>
                  {/* Two different biases: the static baseline vs a run's
                      dynamic spread. Show both so it's clear which is set. */}
                  <div title="Static baseline — set by the scales measurement or by hand">
                    baseline bias{" "}
                    <span className="tabular-nums text-neutral-300">
                      {r.neutral_bias.toFixed(3)}
                    </span>
                  </div>
                  <div className={r.bias_mean != null ? "text-emerald-400" : ""}
                    title="Dynamic bias from an analysed run">
                    {r.bias_mean != null
                      ? `from runs ${r.bias_mean.toFixed(3)} ± ${(r.bias_std ?? 0).toFixed(3)}`
                      : "no run analysed yet"}
                  </div>
                </div>
              )}

              {bikes.length > 0 ? (
                <>
                  <select value="" onChange={(e) => e.target.value && transfer(r.id, e.target.value)}
                    className="mt-2 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1.5 text-xs">
                    <option value="">Set up a bike for {r.name}…</option>
                    {bikes.map((b) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                  <p className="mt-1 text-[10px] text-neutral-600">
                    Opens that bike in Setup Lab using this rider's weight and bias.
                  </p>
                </>
              ) : (
                <p className="mt-2 text-[10px] text-neutral-600">
                  Add a bike below to set one up for this rider.
                </p>
              )}
            </Card>
          ))}
        </Cards>
      </section>

      <section className="space-y-3">
        <Header title="Bikes" action="+ New bike" onAction={onNewBike} />

        <BikeLibraryPicker rider={currentRider} onPick={onLoad} />

        {bikes.length === 0 && (
          <Empty>
            No bikes yet. Pick yours above if it's listed; otherwise
            <b> + New bike</b> opens Setup Lab to type in its geometry. Either
            way, add your fork and shock there, then <b>Save bike to garage</b>.
          </Empty>
        )}

        <Cards>
          {bikes.map((b) => (
            <Card key={b.id} title={b.name}
              onDelete={() => deleteBike(b.id).then(() => refetchBikes()).catch(oops)}>
              <div className="space-y-0.5 text-[11px] text-neutral-500">
                <div>{fmtTravel(b.front_travel_mm)} / {fmtTravel(b.rear_travel_mm)} travel</div>
                <div>{b.fork_damper ?? "—"}</div>
                <div>{b.shock_damper ?? "—"}</div>
              </div>
              <button onClick={() => load(b.id)}
                className="mt-2 w-full rounded bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-500">
                Load into Setup Lab
              </button>
            </Card>
          ))}
        </Cards>
      </section>
    </div>
  );
}

/**
 * Pick a bike from the shipped library instead of typing eight numbers off a
 * geometry chart. Frame data only — springs and dampers stay whatever the
 * Setup Lab already had, because those are per-unit and we don't ship guesses.
 *
 * Goes through the same onLoad() as a saved bike, so it lands in Setup Lab
 * unsaved: it's a starting point you then edit and save, not a garage row.
 */
function BikeLibraryPicker({ rider, onPick }: {
  rider: RiderIn;
  onPick: (config: SetupRequest) => void;
}) {
  const { data: library = [] } = useQuery({
    queryKey: ["bike-library"], queryFn: listBikeLibrary,
  });
  const [slug, setSlug] = useState("");
  const picked = library.find((b) => b.slug === slug);

  if (library.length === 0) return null;

  const use = (e: BikeLibraryEntry) => onPick({
    ...defaultSetup,
    // Keep whoever is set up in Setup Lab; only the frame changes here.
    rider,
    bike: {
      name: e.name,
      wheelbase_mm: e.wheelbase_mm,
      chainstay_mm: e.chainstay_mm,
      bb_height_mm: e.bb_height_mm,
      head_angle_deg: e.head_angle_deg,
      front_travel_mm: e.front_travel_mm,
      rear_travel_mm: e.rear_travel_mm,
      shock_stroke_mm: e.shock_stroke_mm,
      bike_mass_kg: e.bike_mass_kg ?? defaultSetup.bike.bike_mass_kg,
      leverage: { avg: e.avg_lr, progression_pct: e.progression_pct },
      // defaultSetup's flip-chip settings belong to the Spire, not to this.
      geometry_options: undefined,
    },
    // Travel and stroke are frame facts, so the spring strokes follow the
    // bike. Everything else about the springs and dampers belongs to
    // whatever fork and shock are fitted, which we don't know: no tokens
    // (or spacers would come back in another fork's token size) and no click
    // counts (or clicks would be read off another damper). The piston areas
    // stay as placeholders until you calibrate.
    fork_spring: { ...defaultSetup.fork_spring, stroke_mm: e.front_travel_mm,
      spacer_volume_cc: 0, token_cc: null, max_tokens: null },
    shock_spring: { ...defaultSetup.shock_spring, stroke_mm: e.shock_stroke_mm,
      spacer_volume_cc: 0, token_cc: null, max_tokens: null },
    fork_damper: null,
    shock_damper: null,
  });

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-sm font-semibold">Start from a known bike</div>
      <div className="flex flex-wrap gap-2">
        <select value={slug} onChange={(ev) => setSlug(ev.target.value)}
          className="min-w-0 flex-1 rounded border border-neutral-700 bg-neutral-800 px-2 py-2 text-xs">
          <option value="">Choose a bike…</option>
          {library.map((b) => (
            <option key={b.slug} value={b.slug}>
              {b.name} — {b.front_travel_mm}/{b.rear_travel_mm}mm
            </option>
          ))}
        </select>
        <button onClick={() => picked && use(picked)} disabled={!picked}
          className="rounded bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-500 disabled:bg-neutral-700">
          Load into Setup Lab
        </button>
      </div>
      {picked ? (
        <p className="mt-1.5 text-[11px] text-neutral-400">
          {picked.suspension_type}. Geometry {picked.years[0]}–{picked.years[1]},{" "}
          size {picked.size}, from{" "}
          <a href={picked.source} target="_blank" rel="noreferrer"
            className="text-sky-400 hover:text-sky-300">the published chart</a>.
          Leverage {picked.avg_lr}:1 avg,{" "}
          <span className={ESTIMATED.has(picked.progression_source) ? "text-amber-400" : ""}>
            {picked.progression_pct}% progression ({picked.progression_source})
          </span>.
          Springs, dampers and build weight are still yours to enter.
        </p>
      ) : (
        <p className="mt-1.5 text-[11px] text-neutral-400">
          Frame geometry and travel only — you still enter the fork, shock and
          clicks, because those vary per unit.
        </p>
      )}
    </div>
  );
}

// Progression figures nobody has checked against a real curve. Flagged rather
// than hidden, same rule as the reverse-fitted piston areas.
const ESTIMATED = new Set(["estimate", "default"]);

function AddRiderForm({ prefill, units, onSaved, onCancel }: {
  prefill: RiderIn; units: Units;
  onSaved: () => void; onCancel: () => void;
}) {
  // Pre-filled from the current Setup Lab rider, but every field is editable
  // so a second, different rider can actually be created here.
  const [name, setName] = useState(prefill.name);
  const [mass, setMass] = useState(fmtMass(prefill.mass_kg, units.mass));
  const [bias, setBias] = useState(String(prefill.neutral_bias));
  const [busy, setBusy] = useState(false);
  const problem = check(mass, bias);

  const save = () => {
    setBusy(true);
    saveRider({
      ...prefill,
      name: name.trim() || "rider",
      mass_kg: displayToKg(parseFloat(mass), units.mass),
      neutral_bias: parseFloat(bias),
    }).then(onSaved).catch(oops).finally(() => setBusy(false));
  };

  return (
    <div className="rounded-lg border border-neutral-700 bg-neutral-900 p-3">
      <div className="grid gap-2 sm:grid-cols-3">
        <Field label="Name" value={name} onChange={setName} />
        <Field label={`Mass (${units.mass})`} value={mass} onChange={setMass} type="number" />
        <Field label="Neutral bias" value={bias} onChange={setBias} type="number" />
      </div>
      <p className="mt-1 text-[10px] text-neutral-600">
        Neutral bias is where your weight sits, as a fraction of wheelbase from
        the rear axle (0.5 = centred). Measure it properly with two scales in
        Setup Lab rather than guessing.
      </p>
      {problem && <p className="mt-1 text-[11px] text-amber-400">{problem}</p>}
      <div className="mt-2 flex gap-2">
        <button onClick={save} disabled={busy || !name.trim() || !!problem}
          className="rounded bg-sky-600 px-3 py-1 text-xs font-medium text-white disabled:bg-neutral-700">
          {busy ? "Saving…" : "Save rider"}
        </button>
        <button onClick={onCancel}
          className="rounded bg-neutral-800 px-3 py-1 text-xs text-neutral-300">
          Cancel
        </button>
      </div>
    </div>
  );
}

function EditRiderForm({ rider, units, onSaved, onCancel }: {
  rider: RiderProfile; units: Units;
  onSaved: () => void; onCancel: () => void;
}) {
  const [mass, setMass] = useState(fmtMass(rider.mass_kg, units.mass));
  const [bias, setBias] = useState(String(rider.neutral_bias));
  const [busy, setBusy] = useState(false);
  const problem = check(mass, bias);

  const save = () => {
    setBusy(true);
    updateRider(rider.id, {
      mass_kg: displayToKg(parseFloat(mass), units.mass),
      neutral_bias: parseFloat(bias),
    }).then(onSaved).catch(oops).finally(() => setBusy(false));
  };

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2">
        <Field label={`Mass (${units.mass})`} value={mass} onChange={setMass} type="number" />
        <Field label="Baseline bias" value={bias} onChange={setBias} type="number" />
      </div>
      {problem && <p className="text-[11px] text-amber-400">{problem}</p>}
      <div className="flex gap-2">
        <button onClick={save} disabled={busy || !!problem}
          className="rounded bg-sky-600 px-2 py-1 text-[11px] font-medium text-white disabled:bg-neutral-700">
          {busy ? "Saving…" : "Save"}
        </button>
        <button onClick={onCancel}
          className="rounded bg-neutral-800 px-2 py-1 text-[11px] text-neutral-300">
          Cancel
        </button>
      </div>
    </div>
  );
}

function Header({ title, action, onAction, actionActive }: {
  title: string; action: string; onAction: () => void; actionActive?: boolean;
}) {
  return (
    <div className="flex items-center justify-between">
      <h2 className="text-sm font-semibold">{title}</h2>
      <button onClick={onAction}
        className={`rounded px-2.5 py-2 text-xs ${actionActive
          ? "bg-neutral-700 text-neutral-100"
          : "bg-neutral-800 text-neutral-200 hover:bg-neutral-700"}`}>
        {action}
      </button>
    </div>
  );
}

function Cards({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
  );
}

function Card({ title, onDelete, children }: {
  title: string; onDelete: () => void; children: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="flex items-start justify-between gap-2">
        {/* min-w-0 + break-words: a long unbroken name (a pasted URL, say)
            used to push the whole page sideways. */}
        <div className="min-w-0 break-words font-medium">{title}</div>
        <button title={`Delete ${title}`}
          onClick={() => { if (confirm(`Delete "${title}"? This can't be undone.`)) onDelete(); }}
          className="-m-1 shrink-0 px-2.5 py-1 text-neutral-600 hover:text-red-400">✕</button>
      </div>
      <div className="mt-1">{children}</div>
    </div>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return (
    <p className="rounded-lg border border-dashed border-neutral-800 px-4 py-3 text-sm text-neutral-500">
      {children}
    </p>
  );
}

function Field({ label, value, onChange, type = "text" }: {
  label: string; value: string; onChange: (v: string) => void; type?: string;
}) {
  return (
    <label className="block">
      <span className="text-xs text-neutral-400">{label}</span>
      <input type={type} value={value} onChange={(e) => onChange(e.target.value)}
        className="mt-0.5 w-full rounded border border-neutral-700 bg-neutral-800 px-2 py-1 text-sm outline-none focus:border-sky-500" />
    </label>
  );
}

const fmtTravel = (v: number | null) => (v == null ? "—" : `${v}mm`);

/**
 * Both rider forms coerced garbage instead of rejecting it: a blank or
 * letters-only mass saved a 0 kg rider, a negative one saved -90 kg, and
 * `parseFloat(bias) || fallback` silently threw away a legitimate 0.
 * Returns the reason a save is blocked, or "" when the numbers are usable.
 */
function check(mass: string, bias: string): string {
  const m = parseFloat(mass), b = parseFloat(bias);
  if (!(m > 0)) return "Mass must be a positive number.";
  if (!(b >= 0 && b <= 1)) return "Bias is a fraction of wheelbase: 0 to 1.";
  return "";
}
