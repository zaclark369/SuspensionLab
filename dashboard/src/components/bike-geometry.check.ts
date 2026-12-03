// Self-check for the side-view geometry. No test framework and no imports
// beyond the code under test: Node strips the types, `ok` does the rest.
//
//   cd dashboard && npm run check:geometry
//
// Covers the things that are easy to get silently backwards: which way each
// end pitches the bike, that a swept posture lands exactly on the bottom-out
// markers, and that a pivot supplied by the rider actually changes the arc.
import type { BikeIn } from "../api.ts";
import { posture, riseAngle, WHEEL_R } from "./bike-geometry.ts";

const ok = (cond: boolean, what: string) => {
  if (!cond) throw new Error(`FAILED: ${what}`);
};
const near = (a: number, b: number, tol: number, what: string) =>
  ok(Math.abs(a - b) < tol, `${what}: ${a} vs ${b} (tol ${tol})`);

const spire: BikeIn = {
  name: "Spire", wheelbase_mm: 1287, chainstay_mm: 446, bb_height_mm: 350,
  head_angle_deg: 63, front_travel_mm: 170, rear_travel_mm: 170,
  shock_stroke_mm: 65, bike_mass_kg: 16.5,
  leverage: { avg: 2.62, progression_pct: 23 },
};

// riseAngle picks the small rotation, and actually delivers the rise asked for.
near(riseAngle({ x: -426, y: -49 }, 0), 0, 1e-12, "no rise, no rotation");
for (const rise of [10, 90, 170]) {
  const v = { x: -426, y: -49 };
  const a = riseAngle(v, rise);
  const y = v.x * Math.sin(a) + v.y * Math.cos(a);
  near(y - v.y, rise, 1e-9, `riseAngle delivers ${rise}mm`);
  ok(Math.abs(a) < Math.PI / 2, "takes the short way round");
}

// Topped out, the drawing reproduces the config's own numbers.
const top = posture(spire, 0, 0);
near(top.headAngle, 63, 1e-9, "static head angle");
near(top.bbHeight, 350, 1e-9, "static BB height");
near(top.front.x - top.rear.x, 1287, 1e-9, "static wheelbase");

// Both wheels stay on the ground in every posture: the frame is what moves.
for (const [f, r] of [[0, 0], [31, 51], [170, 170], [0, 170], [170, 0]]) {
  const p = posture(spire, f, r);
  near(p.rear.y, WHEEL_R, 1e-9, `rear on the ground at ${f}/${r}`);
  near(p.front.y, WHEEL_R, 1e-9, `front on the ground at ${f}/${r}`);
}

// Rear-only compression pitches the nose UP: slacker head angle, lower BB.
const rearOnly = posture(spire, 0, 60);
ok(rearOnly.headAngle < top.headAngle, "rear sag slackens the head angle");
ok(rearOnly.bbHeight < top.bbHeight, "rear sag drops the BB");

// Front-only compression does the opposite: steeper. Getting this backwards
// means the fork is compressing the wrong way along the steering axis.
const frontOnly = posture(spire, 60, 0);
ok(frontOnly.headAngle > top.headAngle, "fork dive steepens the head angle");
ok(frontOnly.bbHeight < top.bbHeight, "fork dive drops the BB");
ok(frontOnly.front.x - frontOnly.rear.x < 1287,
  "fork dive shortens the wheelbase");

// Sag sits between topped out and bottomed out, in order.
const sag = posture(spire, 31, 51);
const bottom = posture(spire, 170, 170);
ok(top.bbHeight > sag.bbHeight && sag.bbHeight > bottom.bbHeight,
  "BB height falls monotonically through travel");

// Sweeping to 100% must land exactly on the bottom-out markers, which come
// from the same call. If these ever diverge, the marker is lying.
const swept = posture(spire, spire.front_travel_mm, spire.rear_travel_mm);
near(swept.front.x, bottom.front.x, 1e-9, "sweep lands on the front marker");
near(swept.bb.y, bottom.bb.y, 1e-9, "sweep lands on the BB marker");

// A different bike draws a different bike.
const phoenix: BikeIn = {
  ...spire, name: "Phoenix", wheelbase_mm: 1240, chainstay_mm: 435,
  bb_height_mm: 342, head_angle_deg: 64.5, rear_travel_mm: 165,
};
const ph = posture(phoenix, 0, 0);
near(ph.headAngle, 64.5, 1e-9, "other bike's head angle");
near(ph.bbHeight, 342, 1e-9, "other bike's BB height");
ok(Math.abs(ph.front.x - top.front.x) > 40, "other bike's wheelbase differs");

// A pivot the rider supplied moves the rear arc. Its y is given from the
// GROUND, so a static bike must still report its configured BB height.
const withPivot: BikeIn = { ...spire, pivots: { main: [430, 560] } };
const a0 = posture(spire, 0, 85);
const a1 = posture(withPivot, 0, 85);
near(posture(withPivot, 0, 0).bbHeight, 350, 1e-9,
  "a supplied pivot doesn't move the static geometry");
ok(Math.abs(a1.pivot.y - a0.pivot.y) > 50, "the supplied pivot is used");
ok(Math.abs(a1.rear.x - a0.rear.x) < 1e-9,
  "rear wheel still sits on its contact patch");
ok(Math.abs(a1.bb.x - a0.bb.x) > 1,
  "a higher pivot swings the axle differently, so the frame sits differently");

console.log("bike-geometry check: OK");
