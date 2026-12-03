# Entering your fork and shock

SuspensionLab ships frame geometry and volume-spacer token sizes, because
both are published and anyone can check them. It does not ship a table of
forks and shocks with piston areas or click counts. Those vary by model year
and by unit, so a shipped number would be a guess with a product name on it.
You enter them instead.

## Damper clicks

Count each adjuster on your own damper, from fully closed to fully open, and
enter the totals. Leave a circuit empty if your damper has no external
adjuster for it.

```jsonc
"fork_damper": {
  "name": "36 GRIP2",      // free text, whatever you call it
  "hsc": 16, "lsc": 12,    // clicks, fully closed to open
  "hsr": 8,  "lsr": 12     // null = no adjuster for that circuit
}
```

Recommendations come back as "x of N from closed". If a damper has a single
rebound adjuster, high- and low-speed rebound are blended into it and the
output says so.

Without click counts, damper suggestions show as fractions of the range
(0 = closed, 1 = open).

## Air springs

The spring model needs the piston area and chamber volume, which
manufacturers rarely publish. The example values are estimates. To make the
pressures match your bike, give the calibrator one pressure you already
trust:

```bash
suspensionlab calibrate examples/transition_spire.yaml --fork-psi 76 --shock-psi 215
```

It fits the piston area so the model reproduces that pressure at your weight
and sag target. The Setup Lab has the same thing as "Calibrate to a known
pressure".

## Volume spacers

Token sizes are published, so these do ship (Getting Started lists them).
Set `token_cc` and `max_tokens` for your fork or shock and spacer
recommendations come back as a whole number of tokens you can actually fit.

## Coil shocks

Enter the spring rate (`rate_n_per_mm`, or lb/in in the dashboard) and the
shock stroke. Nothing needs calibrating.
