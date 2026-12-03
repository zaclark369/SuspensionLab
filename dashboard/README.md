# SuspensionLab Dashboard

The SuspensionLab web UI. To run the whole app on one port instead, build
this (`npm run build`) and run `suspensionlab serve` from the repo root.

## Dev

Runs against the FastAPI backend. From the repo root, start the API:

```bash
./.venv311/Scripts/python.exe -m uvicorn suspensionlab.api:app --reload   # :8000
```

Then, in this directory:

```bash
npm install
npm run dev        # :5173, proxies /api -> :8000
```

## What's in it

- **Setup Lab** — live recalculation against `POST /api/recommend` on any
  input change (rider mass, gradient, sag, progression, pressures, damper
  choice). Center column: leverage curve with sag marker, shock force curve
  (current vs recommended), F/R load-split bar. Right: recommendation card
  (pressures, spacers, damper clicks, rationale).
- **Damper fields** — enter the click counts on your own damper (fully
  closed to open); the card shows "x/N from closed" (blended where an
  adjuster is missing) via `damper_clicks` on the recommend response.
- **Run Analysis** — upload calibration + run (+ optional GPX),
  background job with progress polling (`/api/analyze-video` → `/api/jobs/{id}`),
  bias-vs-time chart (mean ± σ) and per-quartile section table. "Use this
  run's bias in Setup Lab" feeds measured bias into `/api/recommend`.
- **Bias source toggle** — neutral / measured / manual in the
  Setup Lab left column; measured uses a run's mean/σ, manual exposes a slider.
- **Run Log + Compare** — "Send to run log" saves the setup +
  feedback note + tags (harsh/wallowy/balanced/OTB-y) to SQLite; the Run Log
  tab lists runs and diffs any two side-by-side (differences highlighted).
- **Calibrate card** — enter a pressure you know works; fits
  `piston_area_mm2` via `POST /api/calibrate` and applies it to the live setup.
- **Trackside** — read-only, phone-friendly settings card: big
  pressures, damper clicks, spacers. For use at the top of a run.
- **Side view** — a schematic of the bike at the top of the Setup Lab's centre
  column. Faint outline = topped out, solid = the posture predicted at the sag
  target, dashed circles = where the axles and BB end up at full travel. A
  "sweep through travel" slider moves the whole bike through its stroke, and
  the readout underneath shows head angle and BB height static vs. sagged —
  the numbers that actually change when you set sag.
- Charts render curve sample points from the API (no client-side physics).

## Where the drawing comes from

Every coordinate in the side view is computed at runtime in
[BikeView.tsx](src/components/BikeView.tsx) from geometry the config already
carries: `wheelbase_mm`, `chainstay_mm`, `bb_height_mm`, `head_angle_deg`,
travels. It is **generated, not traced** — no silhouette, render or geometry
diagram is copied, and this repo holds no image assets at all. Details the
`Bike` model doesn't carry (wheel radius, fork length, seat angle) are named
constants at the top of that file; they change how the sketch looks, never
what the physics computes.

The rear end swings on a single virtual pivot near the BB. That gets the
travel magnitude right and the axle path plausible, but it is not a real
kinematic model — no bike's linkage is simulated. Two optional, frontend-only
bike fields exist for improving that:

```yaml
suspension_type: single-pivot   # recorded and displayed; drives no math yet
pivots:
  main: [426, 420]              # mm; origin = rear contact patch, y up from ground
```

`pivots.main` replaces the assumed pivot, so the arc matches your bike.
**Only ever take those numbers off a photo you took of a bike you own.**
Lifting them from a company's render or geometry diagram makes a derivative of
their image, which is exactly what this feature is built to avoid.
`tools/check_scope.py` fails the build if any image file appears under
`dashboard/src`, `examples/` or `docs/`.

- **Garage** — riders and bikes. "+ Add rider" creates a rider profile
  (name/mass/bias, pre-filled from Setup Lab but editable); "+ New bike" opens
  Setup Lab with a starting config to edit and save. Each rider card can
  "Set up a bike for <name>", which applies that rider's weight and measured
  bias to a saved bike and opens it in Setup Lab.

## Not yet built

- New-bike wizard (Setup Lab doubles as the editor today).
- Fork force chart tab, spacer shaded region; MapLibre basemap tiles.


## Stack

Vite + React + TypeScript, Tailwind, Recharts, TanStack Query. Node 18+.
