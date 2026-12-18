import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createRun, recommend, saveBike, type SetupRequest } from "./api";
import { defaultSetup } from "./defaults";
import { LeverageChart, SpringForceChart } from "./components/charts";
import { BikeView } from "./components/BikeView";
import { OutputCard, LoadSplitBar } from "./components/OutputCard";
import { NumberField, Select, Slider } from "./components/inputs";
import { RunAnalysis } from "./components/RunAnalysis";
import { RunLog, SaveRunCard } from "./components/runlog";
import { Garage, SaveBikeCard } from "./components/garage";
import { CalibrateCard } from "./components/CalibrateCard";
import { DamperFields, ReboundRefFields } from "./components/DamperFields";
import { SpringFields } from "./components/SpringFields";
import { Trackside } from "./components/Trackside";
import { ScalesCard } from "./components/ScalesCard";
import {
  ConditionsFields, loadConditions, saveConditions, toRequest, type ConditionsState,
} from "./components/ConditionsFields";
import { ShareSetup } from "./components/ShareSetup";
import { GettingStarted } from "./components/GettingStarted";
import {
  displayToKg, displayToPsi, fmtMass, fmtPressure, loadUnits, saveUnits,
  type MassUnit, type PressureUnit, type Units,
} from "./units";

type View = "setup" | "analysis" | "runlog" | "garage" | "trackside" | "start";

export default function App() {
  const [view, setView] = useState<View>("setup");
  const [req, setReq] = useState<SetupRequest>(defaultSetup);
  const [loadedBikeId, setLoadedBikeId] = useState<string | null>(null);
  const [units, setUnits] = useState<Units>(loadUnits);

  const [cond, setCondState] = useState<ConditionsState>(loadConditions);
  const setCond = (s: ConditionsState) => { saveConditions(s); setCondState(s); };
  // Conditions ride along on the request but live outside `req`, so a saved
  // bike never carries one day's weather. Runs do save them.
  const fullReq: SetupRequest = { ...req, conditions: toRequest(cond) };

  const setUnit = (patch: Partial<Units>) =>
    setUnits((u) => { const next = { ...u, ...patch }; saveUnits(next); return next; });

  // Live recalculation: the request object is the query key, so any input
  // edit refetches. keepPreviousData avoids flicker between edits.
  const { data, isFetching, error, isPlaceholderData } = useQuery({
    queryKey: ["recommend", fullReq],
    queryFn: () => recommend(fullReq),
    placeholderData: keepPreviousData,
  });
  // keepPreviousData means a rejected request leaves the last good numbers on
  // screen. Mark them stale, or they read as the answer to the current inputs.
  const stale = isFetching || isPlaceholderData;

  // Persist the current setup + feedback to the run log.
  const qc = useQueryClient();
  const saveMut = useMutation({
    mutationFn: createRun,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["runs"] }),
  });
  const onSaveRun = (note: string, tags: string[]) => {
    if (!data) return;
    saveMut.mutate({
      bike_name: req.bike.name, rider_name: req.rider.name,
      settings: fullReq, result: data,
      bias_mean: req.measured_bias_mean ?? null,
      bias_std: req.measured_bias_std ?? null,
      note, tags, bike_id: loadedBikeId,
    });
  };

  // Garage: persist the current config as a named bike; load restores it.
  const saveBikeMut = useMutation({
    mutationFn: (name: string) => saveBike(name, req),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bikes"] }),
  });
  // Loading a bike (or a transferred rider profile) must also sync the bias
  // toggle, or the card shows "Neutral" while measured bias drives the output.
  const loadBike = (config: SetupRequest, bikeId?: string) => {
    // Bikes saved before the sag window existed don't carry one.
    setReq({ sag_window_pct: defaultSetup.sag_window_pct, ...config });
    // Remember which garage row this came from, so runs saved afterwards can
    // point at it. The bike *name* is stored on the run too — that's the
    // historical record, and it must survive the bike being deleted.
    setLoadedBikeId(bikeId ?? null);
    if (config.measured_bias_mean != null) {
      setMeasuredFromRun({
        mean: config.measured_bias_mean,
        std: config.measured_bias_std ?? 0,
      });
      setBiasSource("measured");
    } else {
      setBiasSource("neutral");
    }
    setView("setup");
  };

  const setBike = (patch: Partial<SetupRequest["bike"]>) =>
    setReq((r) => ({ ...r, bike: { ...r.bike, ...patch } }));
  const setLeverage = (patch: Partial<SetupRequest["bike"]["leverage"]>) =>
    setReq((r) => ({ ...r, bike: { ...r.bike, leverage: { ...r.bike.leverage, ...patch } } }));
  const set = (patch: Partial<SetupRequest>) => setReq((r) => ({ ...r, ...patch }));

  // Bias source: assumed neutral / measured from a run / manual entry.
  const [biasSource, setBiasSource] = useState<"neutral" | "measured" | "manual">("neutral");
  const [measuredFromRun, setMeasuredFromRun] = useState<{ mean: number; std: number } | null>(null);
  const [manualBias, setManualBias] = useState(0.42);

  const applyBias = (
    source: "neutral" | "measured" | "manual",
    opts?: { measured?: { mean: number; std: number }; manual?: number },
  ) => {
    const measured = opts?.measured ?? measuredFromRun;
    const manual = opts?.manual ?? manualBias;
    if (source === "measured" && measured)
      set({ measured_bias_mean: measured.mean, measured_bias_std: measured.std });
    else if (source === "manual")
      set({ measured_bias_mean: manual, measured_bias_std: 0 });
    else set({ measured_bias_mean: null, measured_bias_std: null });
  };
  const chooseBias = (source: "neutral" | "measured" | "manual") => {
    setBiasSource(source);
    applyBias(source);
  };
  const setManual = (v: number) => {
    setManualBias(v);
    if (biasSource === "manual") applyBias("manual", { manual: v });
  };
  const useMeasuredBias = (mean: number, std: number) => {
    const m = { mean, std };
    setMeasuredFromRun(m);
    setBiasSource("measured");
    applyBias("measured", { measured: m });
    setView("setup");
  };

  return (
    <div className="mx-auto max-w-6xl p-4">
      {/* Wraps and lets the tab strip scroll: six tabs + unit toggles don't
          fit a phone, and Trackside is meant to be used on one. */}
      <header className="mb-4 flex flex-wrap items-center justify-between gap-y-2">
        {/* overflow-hidden: the nav's -mx-1 bleed pushed 4px past the page
            padding at 320. The nav still scrolls inside itself. */}
        <div className="flex min-w-0 items-center gap-3 overflow-hidden">
          <h1 className="shrink-0 text-lg font-semibold">SuspensionLab</h1>
          <nav className="-mx-1 flex gap-1 overflow-x-auto px-1 text-sm">
            <TabButton active={view === "garage"} onClick={() => setView("garage")}>
              Garage
            </TabButton>
            <TabButton active={view === "setup"} onClick={() => setView("setup")}>
              Setup Lab
            </TabButton>
            <TabButton active={view === "analysis"} onClick={() => setView("analysis")}>
              Run Analysis
            </TabButton>
            <TabButton active={view === "runlog"} onClick={() => setView("runlog")}>
              Run Log
            </TabButton>
            <TabButton active={view === "trackside"} onClick={() => setView("trackside")}>
              Trackside
            </TabButton>
            <TabButton active={view === "start"} onClick={() => setView("start")}>
              Getting Started
            </TabButton>
          </nav>
        </div>
        <div className="flex items-center gap-3">
          <UnitToggle<MassUnit> value={units.mass} options={["kg", "lb"]}
            onChange={(mass) => setUnit({ mass })} />
          <UnitToggle<PressureUnit> value={units.pressure} options={["psi", "bar"]}
            onChange={(pressure) => setUnit({ pressure })} />
          {view !== "trackside" && (
            <span className="text-xs text-neutral-500">{req.bike.name} · {req.rider.name}</span>
          )}
        </div>
      </header>

      {view === "analysis" ? (
        <RunAnalysis rider={req.rider} onUseBias={useMeasuredBias} />
      ) : view === "runlog" ? (
        <RunLog />
      ) : view === "garage" ? (
        <Garage onLoad={loadBike} onNewBike={() => loadBike(defaultSetup)}
          currentRider={req.rider} units={units} />
      ) : view === "trackside" ? (
        // Without this, a failed recommend leaves Trackside on "Calculating…"
        // forever: it has no controls, so there is nothing to retry with.
        error && !data ? (
          <p className="text-sm text-red-400">
            Can't reach the API ({String((error as Error).message)}). Start the
            server and reload.
          </p>
        ) : (
          <Trackside req={fullReq} rec={data} units={units} />
        )
      ) : view === "start" ? (
        <GettingStarted />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[240px_1fr_320px]">
          {/* Left: inputs */}
          <div className="space-y-3 rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
            {/* Floors are in the *display* unit, so they move with the toggle. */}
            <NumberField label="Rider mass" unit={units.mass}
              min={units.mass === "lb" ? 44 : 20}
              value={Number(fmtMass(req.rider.mass_kg, units.mass))}
              onChange={(v) => set({
                rider: { ...req.rider, mass_kg: displayToKg(v, units.mass) },
              })} />
            <div>
              <span className="text-xs text-neutral-400">Bias source</span>
              <div className="mt-1 flex overflow-hidden rounded border border-neutral-700 text-xs">
                {(["neutral", "measured", "manual"] as const).map((s) => (
                  <button key={s} onClick={() => chooseBias(s)}
                    disabled={s === "measured" && !measuredFromRun}
                    className={`flex-1 px-1 py-2 capitalize ${biasSource === s
                      ? "bg-neutral-700 text-neutral-100"
                      : "text-neutral-400 hover:text-neutral-200"} disabled:opacity-40`}>
                    {s}
                  </button>
                ))}
              </div>
              {biasSource === "measured" && measuredFromRun && (
                <p className="mt-1 text-[11px] text-emerald-300">
                  mean {measuredFromRun.mean.toFixed(3)} · σ {measuredFromRun.std.toFixed(3)}
                </p>
              )}
              {biasSource === "measured" && !measuredFromRun && (
                <p className="mt-1 text-[11px] text-neutral-500">Run an analysis to get measured bias.</p>
              )}
              {biasSource === "manual" && (
                <div className="mt-1">
                  <Slider label="Bias (rear→fwd)" min={0.25} max={0.55} step={0.01}
                    value={manualBias} onChange={setManual} />
                </div>
              )}
            </div>
            <Slider label="Gradient" unit="%" min={0} max={35} value={req.gradient_pct}
              onChange={(v) => set({ gradient_pct: v })} />
            <Slider label="Front sag" unit="%" min={10} max={30} value={req.front_sag_pct}
              onChange={(v) => set({ front_sag_pct: v })} />
            <Slider label="Rear sag" unit="%" min={20} max={40} value={req.rear_sag_pct}
              onChange={(v) => set({ rear_sag_pct: v })} />
            <Slider label="Sag window ±" unit="%" min={0} max={10}
              value={req.sag_window_pct ?? 0}
              onChange={(v) => set({ sag_window_pct: v })} />
            <ConditionsFields value={cond} onChange={setCond} units={units} />
            <hr className="border-neutral-800" />
            <Slider label="Progression" unit="%" min={0} max={35}
              value={req.bike.leverage.progression_pct}
              onChange={(v) => setLeverage({ progression_pct: v })} />
            <NumberField label="Avg leverage" step={0.01} min={0.5}
              value={req.bike.leverage.avg ?? 2.6}
              onChange={(v) => setLeverage({ avg: v })} />
            <NumberField label="Current fork pressure" unit={units.pressure}
              step={units.pressure === "bar" ? 0.1 : 1}
              min={units.pressure === "bar" ? 0.3 : 5}
              value={Number(fmtPressure(req.fork_spring.pressure_psi, units.pressure))}
              onChange={(v) => set({
                fork_spring: {
                  ...req.fork_spring,
                  pressure_psi: displayToPsi(v, units.pressure),
                },
              })} />
            {req.bike.geometry_options && req.bike.geometry_options.length > 0 && (
              <Select label="Geometry setting"
                value={(req.bike.geometry_options.find((o) => o.head_angle_deg === req.bike.head_angle_deg)
                  ?? req.bike.geometry_options[0]).name}
                options={req.bike.geometry_options.map((o) => ({ value: o.name, label: o.name }))}
                onChange={(name) => {
                  const o = req.bike.geometry_options!.find((x) => x.name === name)!;
                  setBike({ head_angle_deg: o.head_angle_deg, bb_height_mm: o.bb_height_mm });
                }} />
            )}
            <NumberField label="Head angle" unit="°" step={0.1} min={50}
              value={req.bike.head_angle_deg}
              onChange={(v) => setBike({ head_angle_deg: v })} />
            <label className="flex items-center gap-2 py-1.5 text-xs text-neutral-400">
              <input type="checkbox" className="h-4 w-4" checked={!!req.use_feedback}
                onChange={(e) => set({ use_feedback: e.target.checked })} />
              Learn from my run log
            </label>
            <hr className="border-neutral-800" />
            <SpringFields label="Fork spring" value={req.fork_spring}
              onChange={(p) => set({ fork_spring: { ...req.fork_spring, ...p } })} />
            <SpringFields label="Shock spring" value={req.shock_spring}
              onChange={(p) => "piston_area_mm2" in req.shock_spring
                && set({ shock_spring: { ...req.shock_spring, ...p } })} />
            <hr className="border-neutral-800" />
            <DamperFields label="Fork damper" value={req.fork_damper}
              onChange={(d) => set({ fork_damper: d })} />
            <DamperFields label="Shock damper" value={req.shock_damper}
              onChange={(d) => set({ shock_damper: d })} />
            <ReboundRefFields value={req.rebound_ref} units={units}
              onChange={(r) => set({ rebound_ref: r })} />
          </div>

          {/* Center: visuals (curve data comes from the API) */}
          <div className="space-y-3">
            <BikeView bike={req.bike} setup={data?.setup} curves={data?.curves}
              frontSagPct={req.front_sag_pct} rearSagPct={req.rear_sag_pct} />
            <LeverageChart curves={data?.curves} />
            <SpringForceChart title="Shock force — current vs recommended"
              curves={data?.curves} />
            {data && (
              <LoadSplitBar front={data.setup.front_load_n} rear={data.setup.rear_load_n} />
            )}
          </div>

          {/* Right: output + save */}
          <div className="space-y-3">
            <OutputCard rec={data} loading={stale} units={units}
              error={error ? String((error as Error).message) : undefined} />
            <ScalesCard bike={req.bike} rider={req.rider} units={units}
              onMeasured={(position, bias, riderMassKg) => set({
                rider: position === "attack"
                  ? { ...req.rider, neutral_bias: bias, mass_kg: riderMassKg }
                  : { ...req.rider, [`${position}_bias`]: bias },
              })} />
            <CalibrateCard req={req} units={units} onApply={(patch) => setReq((r) => ({
              ...r,
              ...(patch.fork ? { fork_spring: { ...r.fork_spring, piston_area_mm2: patch.fork } } : {}),
              // Coil rears have no piston area, so there's nothing to apply.
              ...(patch.shock && "piston_area_mm2" in r.shock_spring
                ? { shock_spring: { ...r.shock_spring, piston_area_mm2: patch.shock } }
                : {}),
            }))} />
            <SaveBikeCard onSave={(name) => saveBikeMut.mutate(name)}
              saving={saveBikeMut.isPending} />
            <SaveRunCard onSave={onSaveRun} saving={saveMut.isPending}
              savedId={saveMut.data?.id ?? null} />
            <ShareSetup req={req} rec={data} units={units} />
          </div>
        </div>
      )}
    </div>
  );
}

function UnitToggle<T extends string>({ value, options, onChange }: {
  value: T; options: readonly T[]; onChange: (v: T) => void;
}) {
  return (
    <div className="flex overflow-hidden rounded border border-neutral-800 text-[11px]">
      {options.map((o) => (
        <button key={o} onClick={() => onChange(o)}
          className={`px-2 py-2 ${value === o
            ? "bg-neutral-800 text-neutral-200"
            : "text-neutral-500 hover:text-neutral-300"}`}>
          {o}
        </button>
      ))}
    </div>
  );
}

function TabButton({ active, onClick, children }: {
  active: boolean; onClick: () => void; children: React.ReactNode;
}) {
  return (
    // The strip scrolls on a phone, so the tab you just pressed can end up
    // off-screen with no visible active state. Bring it back into view.
    // Scroll only the nav. scrollIntoView also scrolls every ancestor,
    // including the overflow-hidden header row, which slid the title off the
    // left edge ("$uspensionLab").
    <button onClick={(e) => {
      onClick();
      const b = e.currentTarget.getBoundingClientRect();
      const nav = e.currentTarget.parentElement!;
      const n = nav.getBoundingClientRect();
      nav.scrollBy({ left: b.left - n.left - (n.width - b.width) / 2, behavior: "smooth" });
    }}
      className={`shrink-0 whitespace-nowrap rounded px-2.5 py-2 ${active
        ? "bg-neutral-800 text-neutral-100"
        : "text-neutral-400 hover:text-neutral-200"}`}>
      {children}
    </button>
  );
}
