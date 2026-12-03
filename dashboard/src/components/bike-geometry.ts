import type { BikeIn } from "../api";

// Geometry for the side-on schematic. Every coordinate is computed here at
// runtime from numbers the config already carries — wheelbase, chainstay, BB
// height, head angle, travel. Nothing is traced or copied from anyone's
// artwork; see dashboard/README.md.
//
// This describes the posture the solver PREDICTS at a given pair of
// compressions. It reads nothing back off the fork or shock.
//
// Kept free of JSX so it runs standalone:
//   node --experimental-strip-types src/components/bike-geometry.check.ts

// ponytail: proportions the Bike model doesn't carry. These set how the sketch
// LOOKS; every part that MOVES is driven by a real field. Tune to taste.
export const WHEEL_R = 371;  // 29" on a trail tyre, rolling radius
const FORK_RAKE = 44;
const FORK_LEN = 570;        // axle-to-crown, long-travel single crown
const HEAD_TUBE = 125;
const BAR_RISE = 70;
const BAR_REACH = 70;
const SEAT_ANGLE = 77;
const SEAT_TUBE = 700;       // BB to saddle, post up
const TT_JUNCTION = 380;     // top tube meets the seat tube, up from the BB
const SADDLE_LEN = 200;
const SHOCK_MOUNT_UP = 235;  // shock's upper eyelet, up the seat tube
const SS_TOP_UP = 230;       // seatstay top, above the chainstay line

export type P = { x: number; y: number };

const add = (a: P, b: P): P => ({ x: a.x + b.x, y: a.y + b.y });
const sub = (a: P, b: P): P => ({ x: a.x - b.x, y: a.y - b.y });
const mul = (a: P, k: number): P => ({ x: a.x * k, y: a.y * k });
const rad = (d: number) => (d * Math.PI) / 180;
const deg = (r: number) => (r * 180) / Math.PI;

function rot(v: P, a: number): P {
  const c = Math.cos(a), s = Math.sin(a);
  return { x: v.x * c - v.y * s, y: v.x * s + v.y * c };
}

// Rotate `v` about the origin until its y component has grown by `rise`.
// Closed form for A*sin(a) + B*cos(a) = C; of the two solutions take the
// smaller rotation, which is the one the linkage actually travels through.
export function riseAngle(v: P, rise: number): number {
  const r = Math.hypot(v.x, v.y);
  if (r === 0) return 0;
  const phi = Math.atan2(v.y, v.x);
  const s = Math.asin(Math.max(-1, Math.min(1, (v.y + rise) / r)));
  const norm = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
  const a1 = norm(s - phi), a2 = norm(Math.PI - s - phi);
  return Math.abs(a1) <= Math.abs(a2) ? a1 : a2;
}

export interface Posture {
  rear: P; front: P; bb: P; pivot: P; ssTop: P;
  crown: P; headTop: P; bars: P; barEnd: P;
  saddle: P; saddleNose: P; ttJunction: P; shockUpper: P;
  headAngle: number; bbHeight: number;
}

// All points at a given pair of compressions (mm of WHEEL travel used).
// Built in the frame's own reference, then rotated + translated so both
// contact patches land on the ground — that levelling rotation IS the pitch
// change, so the dynamic head angle and BB height fall straight out of it.
export function posture(bike: BikeIn, frontMm: number, rearMm: number): Posture {
  const ha = rad(bike.head_angle_deg);
  const u: P = { x: -Math.cos(ha), y: Math.sin(ha) };    // up the steering axis
  const perp: P = { x: Math.sin(ha), y: Math.cos(ha) };  // axle sits ahead of it
  const sa = rad(SEAT_ANGLE);
  const st: P = { x: -Math.cos(sa), y: Math.sin(sa) };

  const rear0: P = { x: 0, y: 0 };
  const front0: P = { x: bike.wheelbase_mm, y: 0 };
  const bb: P = { x: bike.chainstay_mm, y: bike.bb_height_mm - WHEEL_R };

  const axis0 = sub(front0, mul(perp, FORK_RAKE));
  const crown = add(axis0, mul(u, FORK_LEN));
  const headTop = add(axis0, mul(u, FORK_LEN + HEAD_TUBE));
  const bars = add(axis0, mul(u, FORK_LEN + HEAD_TUBE + BAR_RISE));
  const barEnd: P = { x: bars.x + BAR_REACH, y: bars.y };
  const saddle = add(bb, mul(st, SEAT_TUBE));
  const saddleNose: P = { x: saddle.x + SADDLE_LEN, y: saddle.y };
  const ttJunction = add(bb, mul(st, TT_JUNCTION));
  const shockUpper = add(bb, mul(st, SHOCK_MOUNT_UP));

  // ponytail: one virtual pivot stands in for every linkage layout. Travel
  // magnitude is right; the axle path is plausible, not exact. A pivot taken
  // off a photo of your own bike overrides it via bike.pivots.main, and a real
  // per-layout path is the upgrade if bike.suspension_type ever drives math.
  const pivot: P = bike.pivots?.main
    ? { x: bike.pivots.main[0], y: bike.pivots.main[1] - WHEEL_R }
    : { x: bb.x - 20, y: bb.y + 70 };
  const ssTop0: P = {
    x: rear0.x + 0.55 * (pivot.x - rear0.x),
    y: rear0.y + 0.55 * (pivot.y - rear0.y) + SS_TOP_UP,
  };

  // Fork: the axle slides up the steering axis toward the crown.
  const front = add(front0, mul(u, frontMm));
  // Rear: the swingarm swings about the pivot until the axle has risen.
  const a = riseAngle(sub(rear0, pivot), rearMm);
  const rear = add(pivot, rot(sub(rear0, pivot), a));
  const ssTop = add(pivot, rot(sub(ssTop0, pivot), a));

  // Sit it back on the ground: level the axles, then lift to wheel height.
  const lvl = -Math.atan2(front.y - rear.y, front.x - rear.x);
  const to = (p: P): P => {
    const q = rot(sub(p, rear), lvl);
    return { x: q.x, y: q.y + WHEEL_R };
  };
  const crownT = to(crown), axisT = to(axis0);

  return {
    rear: to(rear), front: to(front), bb: to(bb), pivot: to(pivot),
    ssTop: to(ssTop), crown: crownT, headTop: to(headTop), bars: to(bars),
    barEnd: to(barEnd), saddle: to(saddle), saddleNose: to(saddleNose),
    ttJunction: to(ttJunction), shockUpper: to(shockUpper),
    headAngle: deg(Math.atan2(crownT.y - axisT.y, axisT.x - crownT.x)),
    bbHeight: to(bb).y,
  };
}
