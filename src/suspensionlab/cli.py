"""CLI: run the full pipeline or physics-only from a YAML config.

Usage:
  python -m suspensionlab.cli setup examples/sample_bike.yaml
  python -m suspensionlab.cli analyze examples/sample_bike.yaml run.mp4 \
      --calibration cal.mp4 [--gpx run.gpx]
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import yaml

from .models.bike import Bike, LeverageCurve
from .models.rider import Rider
from .models.springs import AirSpring, CoilSpring
from .recommend.engine import recommend

# Rationale/notes contain non-ASCII (≥, ≤, σ). Force UTF-8 stdout/stderr so
# the CLI doesn't die with UnicodeEncodeError on a legacy console codepage
# (e.g. Windows cp1252). No-op where the stream is already UTF-8. Only needs to
# run before we print anything, so it sits below the imports.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")


def load_config(path: str):
    with open(path) as f:
        cfg = yaml.safe_load(f)

    lc_cfg = cfg["bike"]["leverage"]
    if "points" in lc_cfg:
        pts = np.array(lc_cfg["points"], dtype=float)
        leverage = LeverageCurve(pts[:, 0], pts[:, 1])
    else:
        leverage = LeverageCurve.linear(
            cfg["bike"]["rear_travel_mm"], lc_cfg["avg"],
            lc_cfg.get("progression_pct", 20))

    bike = Bike(leverage=leverage,
                **{k: v for k, v in cfg["bike"].items() if k != "leverage"})
    rider = Rider(**cfg["rider"])

    def build_spring(sc):
        cls = CoilSpring if sc.get("type") == "coil" else AirSpring
        return cls(**{k: v for k, v in sc.items() if k != "type"})

    fork = build_spring(cfg["fork_spring"])
    shock = build_spring(cfg["shock_spring"])
    return (bike, rider, fork, shock, cfg.get("targets", {}),
            cfg.get("dampers", {}))


def print_recommendation(rec, damper_cfg=None, shock_spring=None):
    s = rec.setup
    print("\n=== SUSPENSION SETUP ===")
    print(f"Fork pressure:        {s.front_pressure_psi} psi "
          f"(sag {s.front_sag_mm} mm)")
    if s.rear_pressure_psi is not None:
        print(f"Shock pressure:       {s.rear_pressure_psi} psi "
              f"(sag {s.rear_sag_mm} mm wheel / "
              f"{s.rear_shock_stroke_at_sag_mm} mm stroke)")
    else:
        print(f"Coil rate:            {s.rear_coil_lbin} lb/in")
    n = rec.volume_spacer_tokens
    token_cc = getattr(shock_spring, "token_cc", None)
    if n is not None and token_cc:
        print(f"Volume spacers:       {n} x {token_cc}cc token"
              f"{'s' if n != 1 else ''} = {rec.volume_spacers_cc} cc "
              f"(max {shock_spring.max_tokens})")
    else:
        print(f"Volume spacers:       {rec.volume_spacers_cc} cc")
    print(f"Wheel loads (F/R):    {s.front_load_n:.0f} / {s.rear_load_n:.0f} N")
    if damper_cfg and damper_cfg.get("fork") and damper_cfg.get("shock"):
        from .models.dampers import DamperSpec, suggestion_to_clicks
        fd = DamperSpec(**damper_cfg["fork"])
        sd = DamperSpec(**damper_cfg["shock"])
        print(f"\nDamper clicks ({fd.name} / {sd.name}):")
        for k, v in suggestion_to_clicks(rec.dampers, fd, sd).items():
            print(f"  {k:<11} {v}")
    else:
        print("\nDamper (fraction open from closed; multiply by your "
              "damper's click count):")
        print(json.dumps(vars(rec.dampers), indent=2))
    print("\nRationale:")
    for r in rec.rationale:
        print(f"  - {r}")


def run_calibration(bike, rider, fork, shock, targets,
                    fork_psi=None, shock_psi=None):
    """Fit piston area(s) to pressures the rider knows work."""
    from .physics.calibrate import calibrate_piston_area
    from .physics.solver import SetupTargets

    if fork_psi is None and shock_psi is None:
        print("Nothing to calibrate: pass --fork-psi and/or --shock-psi "
              "with a pressure you know works at this rider weight.")
        return

    t = SetupTargets(**targets)
    print("\n=== PISTON AREA CALIBRATION ===")
    print(f"Rider {rider.mass_kg:.0f} kg, sag targets "
          f"{t.front_sag_pct:.0f}% front / {t.rear_sag_pct:.0f}% rear\n")

    for end, psi in (("fork", fork_psi), ("shock", shock_psi)):
        if psi is None:
            continue
        try:
            c = calibrate_piston_area(bike, rider, fork, shock, t, psi, end)
        except ValueError as e:
            print(f"{end}: {e}\n")
            continue
        print(f"{end}: your {psi:.0f} psi vs model "
              f"{c.pressure_before_psi:.1f} psi")
        print(f"  piston_area_mm2: {c.current_area_mm2:.0f} -> "
              f"{c.calibrated_area_mm2:.0f}  ({c.area_change_pct:+.1f}%)")
        print(f"  paste into the {end}_spring block of your config\n")

    print("Calibration is only as good as the sag target above — make sure "
          "it matches how you actually measured.")


def main():
    ap = argparse.ArgumentParser(prog="suspensionlab")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("setup", help="physics-only recommendation")
    p1.add_argument("config")

    p3 = sub.add_parser("calibrate",
                        help="fit piston area to a pressure you know works")
    p3.add_argument("config")
    p3.add_argument("--fork-psi", type=float, default=None,
                    help="a fork pressure known to give good sag for you")
    p3.add_argument("--shock-psi", type=float, default=None,
                    help="a shock pressure known to give good sag for you")

    p5 = sub.add_parser("garage-add",
                        help="save a YAML config into the dashboard's garage")
    p5.add_argument("config", nargs="+", help="one or more YAML configs")
    p5.add_argument("--name", default=None,
                    help="override the bike name (single config only)")
    p5.add_argument("--duplicate", action="store_true",
                    help="add a second copy instead of updating one of the "
                         "same name (default is to update)")

    p6 = sub.add_parser("garage-export",
                        help="write bikes + riders to a JSON backup")
    p6.add_argument("--out", default=None, help="file to write (default stdout)")

    p7 = sub.add_parser("garage-restore",
                        help="load a JSON backup back into the garage")
    p7.add_argument("file")

    p8 = sub.add_parser("serve",
                        help="run the app: API + dashboard on one port")
    p8.add_argument("--port", type=int, default=8000)
    p8.add_argument("--host", default="127.0.0.1")

    p4 = sub.add_parser("scales",
                        help="measure rider bias from a scale under each wheel")
    p4.add_argument("config")
    p4.add_argument("--front-kg", type=float, required=True)
    p4.add_argument("--rear-kg", type=float, required=True)

    p2 = sub.add_parser("analyze", help="full pipeline with rider video")
    p2.add_argument("config")
    p2.add_argument("video")
    p2.add_argument("--calibration", required=True,
                    help="short clip of full-forward/full-back holds")
    p2.add_argument("--gpx", default=None)
    p2.add_argument("--sample-fps", type=float, default=10.0)

    args = ap.parse_args()

    if args.cmd == "serve":
        import uvicorn

        from .api import app, mount_dashboard
        if not mount_dashboard(app):
            print("Dashboard isn't built, serving the API only. To build it:")
            print("  cd dashboard && npm install && npm run build\n")
        print(f"SuspensionLab on http://{args.host}:{args.port}  (ctrl-c to stop)")
        uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
        return

    # Handled before load_config: these don't take a single YAML config.
    if args.cmd == "garage-add":
        from . import garage
        from .configio import config_to_request
        garage.init_db()
        if args.name and len(args.config) > 1:
            ap.error("--name only makes sense with a single config")
        print()
        for path in args.config:
            req = config_to_request(path, name=args.name)
            name = req["bike"]["name"]
            existed = garage.find_by_name(name) is not None
            bike_id = garage.save_bike(name, req, replace=not args.duplicate)
            verb = "updated" if (existed and not args.duplicate) else "added"
            shock_kind = ("coil" if "rate_n_per_mm" in req["shock_spring"]
                          else "air")
            print(f"  {verb} {name!r} ({shock_kind} shock)  [{bike_id[:8]}]")
        print(f"\n{len(garage.list_bikes())} bike(s) in the garage — open the "
              "dashboard's Garage tab.")
        return

    if args.cmd == "garage-export":
        from . import garage
        data = json.dumps(garage.export_all(), indent=2)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(data)
            d = json.loads(data)
            print(f"Wrote {len(d['bikes'])} bike(s), {len(d['riders'])} "
                  f"rider(s) and {len(d['runs'])} run(s) to {args.out}")
        else:
            print(data)
        return

    if args.cmd == "garage-restore":
        from . import garage
        with open(args.file, encoding="utf-8") as f:
            bikes, riders_n, runs_n = garage.restore_all(json.load(f))
        print(f"Restored {bikes} bike(s), {riders_n} new rider(s) and "
              f"{runs_n} new run(s) from {args.file}")
        return

    bike, rider, fork, shock, targets, damper_cfg = load_config(args.config)

    if args.cmd == "calibrate":
        run_calibration(bike, rider, fork, shock, targets,
                        args.fork_psi, args.shock_psi)
        return

    if args.cmd == "scales":
        from .physics.skew import bias_from_scales
        m = bias_from_scales(bike, args.front_kg, args.rear_kg)
        print("\n=== MEASURED RIDER BIAS (two scales, level ground) ===")
        print(f"Scales:        {args.front_kg:.1f} kg front / "
              f"{args.rear_kg:.1f} kg rear  ({m.front_fraction*100:.1f}% front)")
        print(f"Rider mass:    {m.rider_mass_kg:.1f} kg "
              f"(total {m.total_kg:.1f} - bike {bike.bike_mass_kg:.1f})")
        print(f"Measured bias: {m.bias:.3f}   "
              f"(config assumes {rider.neutral_bias:.3f})")
        for w in m.warnings:
            print(f"\n  !! {w}")
        delta = m.bias - rider.neutral_bias
        if abs(delta) >= 0.02:
            print(f"\n  -> {abs(delta):.3f} {'more forward' if delta > 0 else 'more rearward'} "
                  "than assumed. Set this in your config:")
            print(f"     rider.neutral_bias: {m.bias:.3f}")
            print("     (this shifts the F/R load split, so both spring "
                  "recommendations will move)")
        else:
            print("\n  -> close to the assumed value; no change needed.")
        return

    bias = None
    if args.cmd == "analyze":
        from .vision.bias import bias_from_track, calibrate
        from .vision.pose import extract_pose
        cal_track = extract_pose(args.calibration, args.sample_fps)
        scale, offset = calibrate(cal_track, rider.neutral_bias,
                                  rider.forward_bias, rider.back_bias)
        run_track = extract_pose(args.video, args.sample_fps)
        bias = bias_from_track(run_track, scale, offset)
        print(f"Bias: mean={bias.mean:.3f} std={bias.std:.3f} "
              f"p5={bias.percentile(5):.3f} p95={bias.percentile(95):.3f}")
        if args.gpx:
            from .telemetry.sync import load_gpx, sections, sync
            run = sync(bias.timestamps_s, bias.bias, load_gpx(args.gpx))
            print("\nBias by track section:")
            for s in sections(run):
                print(f"  {s['section']}: mean={s['mean']:.3f} std={s['std']:.3f}")

    rec = recommend(bike, rider, fork, shock, bias=bias, **targets)
    print_recommendation(rec, damper_cfg, shock)


if __name__ == "__main__":
    main()
