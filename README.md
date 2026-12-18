# SuspensionLab

![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-proof%20of%20concept-orange)

Mountain bike suspension setup from first principles. Give it your bike's
geometry, your weight, and where that weight sits, and it works out fork and
shock pressure, coil rate, volume spacers, and starting damper clicks.

Factory teams set suspension up from data. Most of us start at "30% sag" and
guess. This is for riders who want to reason about their own setup without a
race truck at the venue.

![The bike drawn from its geometry, swept from topped out to bottomed out and back](.github/media/sag-sweep.gif)

## Does it work?

Not proven yet. It is a proof of concept, and this is exactly how far it has
been checked.

| Bike | What the rider runs | Model | What that shows |
|---|---|---|---|
| Transition Spire LG, air | 215 psi shock, 76 psi fork | 215 / 76 | Calibration, not prediction: piston areas were fitted to these. |
| Commencal Meta TR, air | 89 psi fork | 89 | Calibration, as above. |
| Transition Spire MD, coil | 450-500 lb/in | 375-550 across the owner's 25-35% sag | Independent (nothing fitted). Matches at ~28-30%. |
| Forbidden Dreadnought V2, coil | 550 lb/in | 525-750 across the owner's 25-35% sag | Independent (nothing fitted). Matches at ~33%. |

So: the physics reproduces the pressures it was calibrated to, which proves
the plumbing, not the prediction. The real test is the two coils, where
nothing is fitted and the rider's weight is known. For the sag each owner
aims for, the spring they run falls inside what the model predicts. That's
consistent, not yet precise: a 25-35% sag window covers a wider spread of
springs than the error being chased. More riders with a coil, their weight in
kit, and the exact spring and sag they run would tighten it fast.

There is also a lead to chase on the air side. Fitting piston areas at a
standing-neutral scale reading gives bores that are too big for one part and
too small for another. A single shift in rider position, plausibly attack
stance, puts all three on real hardware at once. Working notes are in
[docs/validation.md](docs/validation.md).

The camera pipeline has never run on real riding footage. Treat it as built
but unproven.

## Quick start

You need Python 3.11 and Node 18+. Python 3.11 matters only for the camera
pipeline (MediaPipe does not install on newer versions); the physics runs on
anything from 3.10.

```bash
git clone https://github.com/zaclark369/SuspensionLab.git
cd SuspensionLab

python3.11 -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[vision,api]"

# Load the example bikes, build the dashboard, and run the whole app
suspensionlab garage-add examples/*.yaml
(cd dashboard && npm install && npm run build)
suspensionlab serve                 # http://127.0.0.1:8000
```

In the Garage, "Start from a known bike" fills in the frame for 25 common
bikes from their manufacturers' published geometry, so you only enter your
fork, shock and weight.

Or just the physics, no dashboard:

```bash
suspensionlab setup examples/transition_spire.yaml
```

For video analysis, download the pose model once (about 5.5 MB):
[models/README.md](models/README.md).

## Getting good numbers out of it

The model is only as good as two inputs, and both are cheap to measure.

1. **Where your weight sits.** Put a bathroom scale under each wheel and stand
   on the bike in your attack position. `suspensionlab scales` (or the Setup
   Lab card) turns the two readings into your fore-aft bias. This replaces the
   biggest assumption in the model.
2. **One pressure you already trust.** If you know a fork or shock pressure
   that works for you, `suspensionlab calibrate` fits the spring's piston
   area to it. Piston areas are rarely published, so this is how the
   pressures stop being estimates.

Damper click counts vary by model year, so you count your own (fully closed to
fully open) and enter them. The app's Getting Started tab walks through all of
this, including where to mount a camera.

![Trackside: the setup as a card to read at the top of the trail](.github/media/trackside.png)

## How it works

1. **Load split** ([physics/skew.py](src/suspensionlab/physics/skew.py)).
   Bike and rider centre of mass on level ground and on a slope give the
   static front and rear wheel loads.
2. **Spring solve** ([physics/solver.py](src/suspensionlab/physics/solver.py)).
   Inverts an air spring (polytropic gas law, spacer aware) or a coil through
   the frame's leverage curve to find the pressure or rate that hits target
   sag.
3. **Rider bias from video** ([vision/](src/suspensionlab/vision/)). MediaPipe
   tracks shoulders and hips from a bar-mounted, rider-facing camera. A short
   calibration clip maps that to a fore-aft bias. The mean refines the load
   split; the spread informs rebound and low-speed compression.
4. **Recommendation** ([recommend/](src/suspensionlab/recommend/)). Springs
   come from the physics. Spacers and damper clicks are heuristics: a frame
   with plenty of progression gets fewer spacers and more high-speed
   compression.
5. **Feedback.** Log each run with a tag (harsh, wallowy, OTB-y, balanced) and
   the damper suggestions shift for that rider over time.

The dashboard (React) has a garage for bikes and riders, the side-view sketch
above, a run log with side-by-side compare, and a phone-sized Trackside card.
One rider profile can be carried across bikes, so a bike you have never set
up starts from how you actually ride.
Set pressure in a warm garage and ride somewhere cold or high, and a
conditions panel tells you what to pump at home so the spring is right on
the trail.

![Setup Lab: the bike drawn at its predicted sag, with the recommended setup alongside](.github/media/setup-lab.png)

## What it will not do

SuspensionLab predicts. It never measures the fork or shock: no sag readback,
no travel sensors, no "measure then correct" loop. Every input describes the
rider (weight, weight distribution, body position) or the bike's published
geometry. That boundary is deliberate and enforced in CI by
[tools/check_scope.py](tools/check_scope.py).

## Limitations

- Damper suggestions are heuristics, not dyno data. Manufacturers tune against
  data that is not public. Treat clicks as starting brackets.
- A single camera sees *apparent* fore-aft movement and mixes in some vertical
  bob. The scales do not have that problem, which is why they come first.
- The air spring model treats the negative chamber crudely. Fine for setup,
  not for force-curve work.
- Leverage curves in the examples are mostly estimated from published
  progression figures, not measured kinematics.

## Contributing

Issues are welcome, especially a bike you have set up and the pressures you
actually run. That is the data that turns calibration into validation.

## License

MIT, see [LICENSE](LICENSE).

## Trademarks and affiliation

This project is **independent, unaffiliated with, and not endorsed or
sponsored by** any bicycle or suspension manufacturer. It is written from
scratch: no manufacturer source code, firmware, or proprietary tuning data was
used.

Product names that appear here are trademarks of their respective owners,
used only to identify which part a setting applies to.

The only component data shipped is published volume-spacer token sizes. Piston
areas and damper click counts in the example configs are one owner's
measurements and fits, not manufacturer specifications. Suspension setup
affects how a bicycle handles: treat all output as a starting point to verify
yourself, not as a manufacturer recommendation.
