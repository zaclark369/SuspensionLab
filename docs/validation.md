# How far the model has been checked

Two kinds of check, and they mean different things.

## Calibration (proves the plumbing, not the prediction)

Air spring piston areas are rarely published, so on the author's two bikes
they were fitted to pressures that already work. The model then reproduces
those pressures, as it should.

| Bike | What's run | Model |
|---|---|---|
| Transition Spire LG, air | 76 psi fork, 215 psi shock | 76 / 215 |
| Commencal Meta TR L | 89 psi fork | 89 |

Two of the three fitted piston areas imply bores the hardware can't have. A
single change in rider position (plausibly attack stance rather than the
standing-neutral scale reading used) puts all three on real bores at once,
so an attack-position scale reading is the next measurement.

## Independent checks (coil shocks)

Coils are the clean test: there's no piston area to fit, so nothing is tuned
to the bike. Both bikes below belong to other riders; weights include an
assumed 4 kg of riding kit, and both owners aim for 25-35% rear sag.

| Bike | Rider | Runs | Model at 25 / 30 / 35% sag | Matches at |
|---|---|---|---|---|
| Transition Spire MD | 72 kg | 450-500 lb/in | 550 / 450 / 375 | ~28-30% |
| Forbidden Dreadnought V2 | 90 kg | 550 lb/in | 750 / 625 / 525 | ~33% |

The spring each rider runs falls inside what the model predicts for the sag
they aim for. That's consistent, not precise: a ten-point sag window covers a
wider spread of springs than the remaining error. An exact sag figure from
each owner, or more riders, would tighten it.

`tests/test_validation.py` pins these results so a physics change that moves
them shows up.

## Not yet checked

- The camera pipeline has never run on real riding footage.
- Leverage curves are straight lines through one published progression
  figure, not measured kinematics.

## Add your bike

Open a "Share a setup" issue with your bike, your weight in riding kit, the
spring or pressure you run, and the sag you aim for. Every one is another
test the model passes or fails, and both outcomes get recorded here.
