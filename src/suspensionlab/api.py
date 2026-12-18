"""FastAPI backend — the seam where the phase-2 React dashboard plugs in.

Run: uvicorn suspensionlab.api:app --reload
"""
from __future__ import annotations

import os
from dataclasses import replace
from typing import Annotated

import numpy as np
from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError

from . import garage, jobs, riders, runs
from .models.bike import Bike, LeverageCurve
from .models.bike_library import load_library
from .models.dampers import DamperSpec, rebound_from_reference, suggestion_to_clicks
from .models.rider import Rider
from .models.springs import AirSpring, CoilSpring
from .models.springs_presets import FORK_TOKENS, SHOCK_TOKENS
from .physics.conditions import garage_psi
from .physics.skew import wheel_loads
from .recommend.engine import recommend
from .recommend.feedback import offsets_from_runs

app = FastAPI(title="SuspensionLab")
jobs.init_db()
runs.init_db()
garage.init_db()
riders.init_db()


def mount_dashboard(app: FastAPI) -> bool:
    """Serve the built dashboard from this same process, so running the app is
    one command instead of a dev server per tier. No-op if it isn't built.

    Mounted last by `suspensionlab serve`, after the /api routes, so the
    catch-all can't shadow them.
    """
    from fastapi.staticfiles import StaticFiles

    dist = os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "dashboard", "dist")
    if not os.path.isdir(os.path.join(dist, "assets")):
        return False
    # html=True so client-side routes fall back to index.html.
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
    return True


def _spring_list(presets: dict) -> list[dict]:
    # Token sizes only. Piston areas and chamber volumes are reverse-fitted
    # estimates, and publishing a guess under a product name lends it
    # authority it hasn't earned — use `calibrate` for those instead.
    return [{
        "id": k,
        "name": p.name,
        "token_cc": p.token_cc,
        "max_tokens": p.max_tokens,
        # Every fittable stack for this part, so the UI can show the real
        # options rather than a cc figure you have to convert yourself.
        "token_options": [{"tokens": n, "cc": round(n * p.token_cc, 2)}
                          for n in range(p.max_tokens + 1)],
    } for k, p in presets.items()]


@app.get("/api/spring-presets")
def api_spring_presets():
    """Published, measurable token volumes per product. Deliberately excludes
    piston area and chamber volume: those are estimates, not specifications."""
    return {"fork": _spring_list(FORK_TOKENS),
            "shock": _spring_list(SHOCK_TOKENS)}


@app.get("/api/bike-library")
def api_bike_library():
    """Published frame data for common bikes: geometry, travel, stroke.

    A starting point for the Setup Lab, not a spec sheet — every field is
    editable once loaded, and `progression_source` says which entries have a
    real leverage figure behind them. Read-only: adding a bike is a pull
    request against the YAML, not a POST.
    """
    return load_library()


# Sanity bounds at the API boundary. Generous on purpose: they exist to reject
# typos and unit mix-ups (a -90 kg rider, a bias of 7.5, kg typed into an lb
# field), not to second-guess an unusual bike. The dashboard checks too, but
# the API is the only place every client passes through.
Name = Annotated[str, Field(max_length=200)]
Positive = Annotated[float, Field(gt=0)]
NonNeg = Annotated[float, Field(ge=0)]
RiderKg = Annotated[float, Field(ge=20, le=250)]
Bias = Annotated[float, Field(gt=0, lt=1)]   # fraction of wheelbase from rear axle
Clicks = Annotated[int, Field(ge=1, le=100)]  # adjuster's click count; null = none
Pct = Annotated[float, Field(gt=0, lt=60)]


class LeverageIn(BaseModel):
    points: list[tuple[float, float]] | None = None
    avg: Annotated[float, Field(gt=0.5, lt=6)] | None = None
    progression_pct: Annotated[float, Field(ge=-50, le=100)] = 20.0


class BikeIn(BaseModel):
    name: Name
    wheelbase_mm: Annotated[float, Field(gt=600, lt=2000)]
    chainstay_mm: Annotated[float, Field(gt=250, lt=700)]
    bb_height_mm: Annotated[float, Field(gt=150, lt=500)]
    head_angle_deg: Annotated[float, Field(ge=50, le=80)]
    front_travel_mm: Annotated[float, Field(gt=0, le=300)]
    rear_travel_mm: Annotated[float, Field(gt=0, le=300)]
    shock_stroke_mm: Annotated[float, Field(gt=0, le=120)]
    bike_mass_kg: Annotated[float, Field(gt=3, le=50)] = 16.0
    leverage: LeverageIn


class RiderIn(BaseModel):
    name: Name
    mass_kg: RiderKg
    height_mm: Annotated[float, Field(gt=1000, lt=2300)] = 1780
    cog_height_mm: Annotated[float, Field(gt=300, lt=2000)] = 1000
    neutral_bias: Bias = 0.42
    # Weighed extremes; they calibrate the camera.
    forward_bias: Bias | None = None
    back_bias: Bias | None = None


class AirIn(BaseModel):
    piston_area_mm2: Positive
    chamber_volume_cc: Positive
    stroke_mm: Positive
    pressure_psi: Annotated[float, Field(ge=0, le=1000)] = 100
    spacer_volume_cc: NonNeg = 0
    # Real, measurable token size for this product (Zeb 7.5cc, Float X2 0.75cc
    # …). Optional: supply it and the recommendation reports a token COUNT
    # instead of a bare cc figure you can't act on.
    token_cc: Positive | None = None
    max_tokens: Annotated[int, Field(ge=0)] | None = None


class CoilIn(BaseModel):
    """Coil rear spring. Distinguished from AirIn by its required fields —
    no discriminator, so existing air-only payloads keep validating."""
    rate_n_per_mm: Positive
    stroke_mm: Positive
    preload_mm: NonNeg = 0.0


class DamperIn(BaseModel):
    """Click counts as counted on the rider's own damper, fully closed -> open.
    A null circuit means no external adjuster for it."""
    name: Name = ""
    hsc: Clicks | None = None
    lsc: Clicks | None = None
    hsr: Clicks | None = None
    lsr: Clicks | None = None


TempC = Annotated[float, Field(ge=-40, le=50)]
ElevM = Annotated[float, Field(ge=-500, le=5000)]


class ConditionsIn(BaseModel):
    """Where the rider pumps the air spring vs where they ride it. On a lift
    day, "trail" means the middle of the descent."""
    garage_temp_c: TempC = 20
    garage_elev_m: ElevM = 0
    trail_temp_c: TempC = 20
    trail_elev_m: ElevM = 0


class ReboundRefIn(BaseModel):
    """The rebound the rider already likes on this bike, clicks from closed,
    and the rider weight and temperature it was set at. Rebound is per
    damper, so this lives on the bike, not the rider."""
    fork_clicks: Annotated[int, Field(ge=0, le=100)] | None = None
    shock_clicks: Annotated[int, Field(ge=0, le=100)] | None = None
    rider_kg: RiderKg | None = None      # None = the current rider weight
    temp_c: TempC = 20


def _damper_spec(value) -> DamperSpec | None:
    """Inline spec, or nothing."""
    if value is None:
        return None
    if isinstance(value, str):
        # Legacy saved config holding a preset id. The tables are gone, so
        # there is nothing to resolve it to — re-enter the clicks.
        return None
    return DamperSpec(name=value.name or "custom", hsc=value.hsc,
                      lsc=value.lsc, hsr=value.hsr, lsr=value.lsr)


class SetupRequest(BaseModel):
    bike: BikeIn
    rider: RiderIn
    fork_spring: AirIn
    shock_spring: AirIn | CoilIn
    gradient_pct: Annotated[float, Field(ge=0, le=100)] = 30
    front_sag_pct: Pct = 20
    rear_sag_pct: Pct = 30
    measured_bias_mean: Bias | None = None
    measured_bias_std: Annotated[float, Field(ge=0, lt=1)] | None = None
    # Inline spec: click counts as counted on the rider's own damper. A bare
    # string is a legacy preset id from a saved config and resolves to nothing.
    fork_damper: DamperIn | str | None = None
    shock_damper: DamperIn | str | None = None
    # Nudge the damper heuristic using this rider's logged run feedback.
    use_feedback: bool = False
    # Riders aim for a sag range ("25-35%"), not a point. When set, the
    # response also solves sag -w and +w, so the answer is a bracket.
    sag_window_pct: Annotated[float, Field(ge=0, le=10)] = 0
    # When set, the response also says what to pump in the garage so the
    # solved pressures hold on the trail.
    conditions: ConditionsIn | None = None
    rebound_ref: ReboundRefIn | None = None


def _curves(bike, shock, rec) -> dict:
    """Chart sample points, straight from the real physics objects, so the
    dashboard renders curves instead of reimplementing the math client-side.
    'recommended' = the same spring with the engine's output applied (spacers
    + pressure for air, the solved rate for a coil)."""
    lc = bike.leverage
    travels = np.linspace(0, bike.rear_travel_mm, 25)
    sag = rec.setup.rear_sag_mm
    if isinstance(shock, CoilSpring):
        rate = (CoilSpring.lbin_to_nmm(rec.setup.rear_coil_lbin)
                if rec.setup.rear_coil_lbin else shock.rate_n_per_mm)
        rec_shock = replace(shock, rate_n_per_mm=rate)
    else:
        rec_shock = shock.with_spacers(rec.volume_spacers_cc)
        if rec.setup.rear_pressure_psi is not None:
            rec_shock = rec_shock.with_pressure(rec.setup.rear_pressure_psi)
    strokes = np.linspace(0, shock.stroke_mm * 0.98, 40)
    return {
        "leverage": [[float(t), float(lc.lr_at(t))] for t in travels],
        "leverage_sag": [float(sag), float(lc.lr_at(sag))],
        "shock_force": [[float(s), float(shock.force_at(s)),
                         float(rec_shock.force_at(s))] for s in strokes],
    }


def _build(req: SetupRequest):
    """SetupRequest -> physics objects (shared by recommend + calibrate)."""
    lv = req.bike.leverage
    leverage = (LeverageCurve(np.array([p[0] for p in lv.points]),
                              np.array([p[1] for p in lv.points]))
                if lv.points else
                LeverageCurve.linear(req.bike.rear_travel_mm, lv.avg,
                                     lv.progression_pct))
    bike = Bike(leverage=leverage,
                **req.bike.model_dump(exclude={"leverage"}))
    rider = Rider(**req.rider.model_dump())
    # token_cc/max_tokens flow into AirSpring so the engine can round spacer
    # recommendations to whole tokens.
    fork = AirSpring(**req.fork_spring.model_dump())
    shock = (CoilSpring(**req.shock_spring.model_dump())
             if isinstance(req.shock_spring, CoilIn)
             else AirSpring(**req.shock_spring.model_dump()))
    return bike, rider, fork, shock


def _tokens(spring, rec) -> dict | None:
    """Report the recommendation's spacer volume as a fittable token stack.
    Coil shocks have no tokens."""
    if not getattr(spring, "token_cc", None) or rec.volume_spacer_tokens is None:
        return None
    return {
        "count": rec.volume_spacer_tokens,
        "token_cc": spring.token_cc,
        "max_tokens": spring.max_tokens,
        "cc": round(rec.volume_spacers_cc, 2),
    }


def _apply_rebound_ref(req, bike, rider, bias, fd, sd, clicks) -> list[str]:
    """Replace the heuristic rebound with the rider's reference, nudged for
    load and cold. Writes into `clicks`; returns rationale lines."""
    ref = req.rebound_ref
    b = bias.mean if bias is not None else None
    now = wheel_loads(bike, rider, 0.0, b)
    then = wheel_loads(bike, replace(rider, mass_kg=ref.rider_kg or rider.mass_kg),
                       0.0, b)
    trail = req.conditions.trail_temp_c if req.conditions else None
    out = []
    for end, ref_clicks, spec, ratio in (
            ("fork", ref.fork_clicks, fd, now.front_load_n / then.front_load_n),
            ("shock", ref.shock_clicks, sd, now.rear_load_n / then.rear_load_n)):
        if ref_clicks is None or spec.lsr is None:
            continue
        n, notes = rebound_from_reference(
            ref_clicks, load_ratio=ratio, ref_temp_c=ref.temp_c,
            trail_temp_c=trail, max_clicks=spec.lsr)
        clicks[f"{end}_lsr"] = f"{n}/{spec.lsr} from closed  (from your reference)"
        why = "; ".join(notes) if notes else "no change needed"
        out.append(f"{end.capitalize()} rebound from your reference of "
                   f"{ref_clicks}: {why}.")
    return out


@app.post("/api/recommend")
def api_recommend(req: SetupRequest):
    bike, rider, fork, shock = _build(req)

    bias = None
    if req.measured_bias_mean is not None:
        from .vision.bias import BiasSeries
        # Carry the measured summary stats deterministically: a 2-point series
        # [m-s, m+s] has exactly mean m and std s, and the engine only reads
        # bias.mean / bias.std. No fabricated random samples.
        m, s = req.measured_bias_mean, req.measured_bias_std or 0.0
        bias = BiasSeries(np.array([0.0, 1.0]), np.array([m - s, m + s]))

    # Feedback is matched on rider NAME: runs don't carry a rider_id yet
    # so two riders sharing a name would pool.
    feedback = None
    if req.use_feedback:
        mine = [r for r in runs.list_runs()
                if r["rider_name"] == req.rider.name]
        feedback = offsets_from_runs(mine)

    rec = recommend(bike, rider, fork, shock, bias=bias,
                    gradient_pct=req.gradient_pct,
                    front_sag_pct=req.front_sag_pct,
                    rear_sag_pct=req.rear_sag_pct,
                    feedback=feedback)

    # Render fraction-open suggestions into real clicks when the caller picked
    # a fork + shock damper. Unknown ids are ignored (clicks stay null).
    damper_clicks = None
    fd = _damper_spec(req.fork_damper)
    sd = _damper_spec(req.shock_damper)
    if fd and sd:
        damper_clicks = suggestion_to_clicks(rec.dampers, fd, sd)

    # Across a typical sag preference the right spring moves more than the
    # model's error, so show both ends rather than imply one right answer.
    sag_window = None
    if req.sag_window_pct:
        def at(step: float) -> dict:
            f = max(req.front_sag_pct + step, 1.0)
            r = max(req.rear_sag_pct + step, 1.0)
            s = recommend(bike, rider, fork, shock, bias=bias,
                          gradient_pct=req.gradient_pct,
                          front_sag_pct=f, rear_sag_pct=r).setup
            return {"front_sag_pct": f, "rear_sag_pct": r,
                    "front_pressure_psi": s.front_pressure_psi,
                    "rear_pressure_psi": s.rear_pressure_psi,
                    "rear_coil_lbin": s.rear_coil_lbin}
        w = req.sag_window_pct
        sag_window = {"pct": w, "firmer": at(-w), "softer": at(w)}

    garage = None
    rationale = list(rec.rationale)
    if req.conditions:
        c = req.conditions.model_dump()
        s = rec.setup
        garage = {
            "front_pressure_psi": round(garage_psi(s.front_pressure_psi, **c), 1),
            "rear_pressure_psi": (round(garage_psi(s.rear_pressure_psi, **c), 1)
                                  if s.rear_pressure_psi is not None else None),
        }
        rationale.append("Pressures are trail targets; pump the garage values. "
                         "Air pressure rises as the shock heats on a long run "
                         "and comes back when it cools, so don't adjust it hot.")

    if req.rebound_ref and damper_clicks is not None:
        rationale += _apply_rebound_ref(req, bike, rider, bias, fd, sd,
                                        damper_clicks)

    return {
        "garage": garage,
        "sag_window": sag_window,
        "setup": vars(rec.setup),
        "dampers": vars(rec.dampers),
        "damper_clicks": damper_clicks,
        "volume_spacers_cc": rec.volume_spacers_cc,
        "shock_tokens": _tokens(req.shock_spring, rec),
        "rationale": rationale,
        "curves": _curves(bike, shock, rec),
    }


# Clips are meant to be pre-trimmed (see the spec's ingest guidance); this
# stops a stray multi-GB file filling the disk. Override per deployment.
MAX_UPLOAD_MB = float(os.environ.get("SUSPENSIONLAB_MAX_UPLOAD_MB", "500"))


def _save_upload(up: UploadFile, dest: str, limit_bytes: int) -> None:
    """Stream an upload to disk, aborting if it exceeds the limit."""
    written = 0
    with open(dest, "wb") as f:
        while chunk := up.file.read(1024 * 1024):
            written += len(chunk)
            if written > limit_bytes:
                f.close()
                os.remove(dest)
                raise HTTPException(
                    status_code=413,
                    detail=f"{up.filename!r} exceeds the "
                           f"{MAX_UPLOAD_MB:.0f} MB limit — pre-trim the clip "
                           "(and re-encode with `ffmpeg -c:v libx264`).")
            f.write(chunk)


@app.post("/api/analyze-video")
async def api_analyze_video(background: BackgroundTasks,
                            run: UploadFile, calibration: UploadFile,
                            gpx: UploadFile | None = None,
                            neutral_bias: float = Form(0.42, gt=0, lt=1),
                            forward_bias: float | None = Form(None, gt=0, lt=1),
                            back_bias: float | None = Form(None, gt=0, lt=1),
                            sample_fps: float = Form(10.0)):
    """Save the uploads, create a job, and process it in the background.
    Poll GET /api/jobs/{id} for progress + result."""
    media = os.path.join(jobs.DATA_DIR, "media")
    os.makedirs(media, exist_ok=True)
    job_id = jobs.create_job()
    limit = int(MAX_UPLOAD_MB * 1024 * 1024)

    paths: dict = {}
    for key, up in (("run", run), ("calibration", calibration), ("gpx", gpx)):
        if up is None:
            continue
        dest = os.path.join(media, f"{job_id}_{key}_{up.filename}")
        try:
            _save_upload(up, dest, limit)
        except HTTPException:
            for done in paths.values():   # don't leave partial uploads behind
                os.remove(done)
            raise
        paths[key] = dest

    background.add_task(jobs.run_job, job_id, paths,
                        neutral_bias=neutral_bias, forward_bias=forward_bias,
                        back_bias=back_bias, sample_fps=sample_fps)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str):
    job = jobs.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job


class ScalesRequest(BaseModel):
    bike: BikeIn
    front_kg: Positive
    rear_kg: Positive


@app.post("/api/scales")
def api_scales(req: ScalesRequest):
    """Measure rider fore-aft bias directly from a scale under each wheel.

    This is the static counterpart to the camera: it replaces the assumed
    `neutral_bias`, where the video pipeline measures the dynamic spread.
    """
    from .physics.skew import bias_from_scales

    lv = req.bike.leverage
    leverage = (LeverageCurve(np.array([p[0] for p in lv.points]),
                              np.array([p[1] for p in lv.points]))
                if lv.points else
                LeverageCurve.linear(req.bike.rear_travel_mm, lv.avg,
                                     lv.progression_pct))
    bike = Bike(leverage=leverage, **req.bike.model_dump(exclude={"leverage"}))
    try:
        m = bias_from_scales(bike, req.front_kg, req.rear_kg)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"bias": round(m.bias, 4), "rider_mass_kg": round(m.rider_mass_kg, 1),
            "front_fraction": round(m.front_fraction, 4),
            "total_kg": round(m.total_kg, 1), "warnings": m.warnings}


class CalibrateRequest(SetupRequest):
    fork_psi: Positive | None = None
    shock_psi: Positive | None = None


@app.post("/api/calibrate")
def api_calibrate(req: CalibrateRequest):
    """Fit piston area(s) to pressures the rider knows work on this bike."""
    from .physics.calibrate import calibrate_piston_area
    from .physics.solver import SetupTargets

    bike, rider, fork, shock = _build(req)
    targets = SetupTargets(gradient_pct=req.gradient_pct,
                           front_sag_pct=req.front_sag_pct,
                           rear_sag_pct=req.rear_sag_pct)

    out: dict = {}
    for end, psi in (("fork", req.fork_psi), ("shock", req.shock_psi)):
        if psi is None:
            continue
        try:
            c = calibrate_piston_area(bike, rider, fork, shock, targets,
                                      psi, end)
        except ValueError as e:
            out[end] = {"error": str(e)}
            continue
        out[end] = {
            "known_pressure_psi": c.known_pressure_psi,
            "pressure_before_psi": round(c.pressure_before_psi, 1),
            "current_area_mm2": c.current_area_mm2,
            "calibrated_area_mm2": c.calibrated_area_mm2,
            "area_change_pct": round(c.area_change_pct, 1),
        }
    if not out:
        raise HTTPException(status_code=400,
                            detail="pass fork_psi and/or shock_psi")
    return out


class RunIn(BaseModel):
    bike_name: str = ""
    rider_name: str = ""
    settings: dict = {}        # the SetupRequest used
    result: dict = {}          # the recommendation (setup, damper_clicks, …)
    bias_mean: float | None = None
    bias_std: float | None = None
    note: str = ""
    tags: list[str] = []
    # Ids of the garage/rider rows this run came from. The *_name strings stay
    # alongside them on purpose: they record what the bike was called at the
    # time, so deleting a bike doesn't blank out the history.
    rider_id: str | None = None
    bike_id: str | None = None


class ActualClicksIn(BaseModel):
    """Where the rider left each adjuster, in clicks from fully closed.

    Same four circuits as `DamperIn`, but a different quantity: `DamperIn.lsc`
    is how many clicks that adjuster *has*, this is which one it's *on*.
    Null means untouched or no such adjuster. 0 is valid: fully closed.
    """
    name: Name = ""
    hsc: Annotated[int, Field(ge=0, le=100)] | None = None
    lsc: Annotated[int, Field(ge=0, le=100)] | None = None
    hsr: Annotated[int, Field(ge=0, le=100)] | None = None
    lsr: Annotated[int, Field(ge=0, le=100)] | None = None


class ActualIn(BaseModel):
    """What the rider actually dialed in, as opposed to what was recommended.

    Every field optional — a rider who only changed rebound sends only that.
    """
    front_psi: NonNeg | None = None
    rear_psi: NonNeg | None = None
    spacers_cc: NonNeg | None = None
    fork_damper: ActualClicksIn | None = None
    shock_damper: ActualClicksIn | None = None
    note: str = ""


@app.post("/api/runs")
def api_create_run(run: RunIn):
    return {"id": runs.create_run(run.model_dump())}


@app.get("/api/runs")
def api_list_runs():
    return runs.list_runs()


@app.get("/api/runs/{run_id}")
def api_get_run(run_id: str):
    r = runs.get_run(run_id)
    if r is None:
        raise HTTPException(status_code=404, detail="run not found")
    return r


@app.put("/api/runs/{run_id}/actual")
def api_set_run_actual(run_id: str, actual: ActualIn):
    """Record what the rider actually dialed in for this run.

    Rider input, like every other field in the app — not a readback of the
    suspension's own state.
    """
    if not runs.set_actual(run_id, actual.model_dump()):
        raise HTTPException(status_code=404, detail="run not found")
    return runs.get_run(run_id)


@app.post("/api/runs/{run_id}/activity")
def api_upload_activity(run_id: str, file: UploadFile):
    """Attach the lap markers from a head unit's TCX export to this run.

    Laps are how a setting change gets pinned to a point in the ride: press
    lap on the head unit when you change something, then read the lap table
    here. Re-uploading the same export replaces the laps rather than
    accumulating them.
    """
    if runs.get_run(run_id) is None:
        raise HTTPException(status_code=404, detail="run not found")

    media = os.path.join(jobs.DATA_DIR, "media")
    os.makedirs(media, exist_ok=True)
    dest = os.path.join(media, f"{run_id}_activity_{file.filename}")
    _save_upload(file, dest, int(MAX_UPLOAD_MB * 1024 * 1024))

    from .telemetry.sync import load_tcx
    try:
        laps, activity_start = load_tcx(dest)
    except Exception as e:                      # malformed XML or no laps
        os.remove(dest)
        raise HTTPException(
            status_code=400,
            detail=f"Could not read laps from {file.filename!r}: {e}. "
                   "Export the activity from Garmin Connect as TCX — GPX has "
                   "no lap element.") from e

    runs.set_laps(run_id, laps, activity_start)
    return {"laps": laps, "activity_start": activity_start}


@app.delete("/api/runs/{run_id}")
def api_delete_run(run_id: str):
    runs.delete_run(run_id)
    return {"deleted": run_id}


class RiderSave(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    mass_kg: RiderKg
    height_mm: Annotated[float, Field(gt=1000, lt=2300)] = 1780
    cog_height_mm: Annotated[float, Field(gt=300, lt=2000)] = 1000
    neutral_bias: Bias = 0.42
    forward_bias: Bias | None = None
    back_bias: Bias | None = None
    bias_mean: Bias | None = None
    bias_std: NonNeg | None = None
    bias_source: str | None = None


class BiasProfile(BaseModel):
    bias_mean: Bias
    bias_std: NonNeg = 0.0
    source: str = "measured"


@app.post("/api/riders")
def api_save_rider(rider: RiderSave):
    return {"id": riders.save_rider(rider.model_dump())}


@app.get("/api/riders")
def api_list_riders():
    return riders.list_riders()


@app.get("/api/riders/{rider_id}")
def api_get_rider(rider_id: str):
    r = riders.get_rider(rider_id)
    if r is None:
        raise HTTPException(status_code=404, detail="rider not found")
    return r


class RiderPatch(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    mass_kg: RiderKg | None = None
    height_mm: Annotated[float, Field(gt=1000, lt=2300)] | None = None
    cog_height_mm: Annotated[float, Field(gt=300, lt=2000)] | None = None
    neutral_bias: Bias | None = None
    forward_bias: Bias | None = None
    back_bias: Bias | None = None


@app.patch("/api/riders/{rider_id}")
def api_update_rider(rider_id: str, patch: RiderPatch):
    """Update a rider's stats — including `neutral_bias`, the STATIC baseline
    that a two-scale measurement replaces."""
    if riders.get_rider(rider_id) is None:
        raise HTTPException(status_code=404, detail="rider not found")
    return riders.update_rider(rider_id, patch.model_dump())


@app.put("/api/riders/{rider_id}/bias")
def api_set_bias(rider_id: str, profile: BiasProfile):
    """Store a measured bias profile — typically from an analysed run."""
    if riders.get_rider(rider_id) is None:
        raise HTTPException(status_code=404, detail="rider not found")
    riders.set_bias_profile(rider_id, profile.bias_mean, profile.bias_std,
                            profile.source)
    return riders.get_rider(rider_id)


@app.delete("/api/riders/{rider_id}")
def api_delete_rider(rider_id: str):
    riders.delete_rider(rider_id)
    return {"deleted": rider_id}


@app.post("/api/riders/{rider_id}/apply/{bike_id}")
def api_transfer(rider_id: str, bike_id: str):
    """Phase 3 — cross-bike transfer. Apply a rider's saved profile (stats +
    measured bias) to a saved bike, and return the resulting recommendation
    alongside the config, so a bike you've never set up starts from how you
    actually ride."""
    rider = riders.get_rider(rider_id)
    if rider is None:
        raise HTTPException(status_code=404, detail="rider not found")
    bike = garage.get_bike(bike_id)
    if bike is None:
        raise HTTPException(status_code=404, detail="bike not found")

    config = riders.apply_to_config(rider, bike["config"])
    try:
        req = SetupRequest(**config)
    except ValidationError as e:
        # A bike saved before the API had bounds can hold values it would now
        # reject. Say so, instead of a bare 500.
        raise HTTPException(
            status_code=422,
            detail=f"Saved bike {bike['name']!r} has out-of-range values; "
                   f"open it in Setup Lab and fix them. {e.errors()[:3]}") from e
    rec = api_recommend(req)
    if req.rebound_ref is None:
        rec["rationale"].append(
            "Rebound doesn't transfer between dampers, so this bike gets the "
            "generic starting point until you save a reference for it.")
    return {"config": config, "recommendation": rec,
            "transferred_bias": rider.get("bias_mean")}


class BikeSave(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=200)]
    config: dict           # a full SetupRequest, so it reloads into Setup Lab


@app.post("/api/bikes")
def api_save_bike(bike: BikeSave):
    return {"id": garage.save_bike(bike.name, bike.config)}


@app.get("/api/bikes")
def api_list_bikes():
    return garage.list_bikes()


@app.get("/api/bikes/{bike_id}")
def api_get_bike(bike_id: str):
    b = garage.get_bike(bike_id)
    if b is None:
        raise HTTPException(status_code=404, detail="bike not found")
    return b


@app.delete("/api/bikes/{bike_id}")
def api_delete_bike(bike_id: str):
    garage.delete_bike(bike_id)
    return {"deleted": bike_id}
