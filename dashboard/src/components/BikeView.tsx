import { useState } from "react";
import { Slider } from "./inputs";
import { posture, WHEEL_R, type P, type Posture } from "./bike-geometry";
import type { BikeIn, Curves, SolvedSetup } from "../api";

// Side-on schematic of the bike. All the geometry lives in bike-geometry.ts
// (which has its own self-check); this file only draws it.

function leverageAt(curves: Curves | undefined, travel: number): number | null {
  const pts = curves?.leverage;
  if (!pts || pts.length === 0) return null;
  for (let i = 1; i < pts.length; i++) {
    if (travel <= pts[i][0]) {
      const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
      const t = x1 === x0 ? 0 : (travel - x0) / (x1 - x0);
      return y0 + (y1 - y0) * t;
    }
  }
  return pts[pts.length - 1][1];
}

export function BikeView({
  bike, setup, curves, frontSagPct, rearSagPct,
}: {
  bike: BikeIn; setup?: SolvedSetup; curves?: Curves;
  frontSagPct: number; rearSagPct: number;
}) {
  // null = show the recommended sag posture; a number = sweeping through travel
  const [scrub, setScrub] = useState<number | null>(null);

  const sagFront = setup?.front_sag_mm ?? 0;
  const sagRear = setup?.rear_sag_mm ?? 0;
  const usedFront = scrub === null
    ? sagFront : (scrub / 100) * bike.front_travel_mm;
  const usedRear = scrub === null
    ? sagRear : (scrub / 100) * bike.rear_travel_mm;

  const top = posture(bike, 0, 0);
  const now = posture(bike, usedFront, usedRear);
  const bottom = posture(bike, bike.front_travel_mm, bike.rear_travel_mm);

  const minX = -WHEEL_R - 30, maxX = bike.wheelbase_mm + WHEEL_R + 30;
  const minY = -60, maxY = Math.max(top.saddle.y, top.barEnd.y) + 60;
  const X = (x: number) => x - minX;
  const Y = (y: number) => maxY - y;
  const lr = leverageAt(curves, usedRear);

  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 flex items-baseline justify-between">
        <span className="text-xs font-medium text-neutral-400">
          {bike.name} — side view {scrub === null ? "at sag" : "through travel"}
        </span>
        <span className="text-[11px] text-neutral-600">
          schematic, generated from geometry
        </span>
      </div>

      <svg viewBox={`0 0 ${maxX - minX} ${maxY - minY}`} className="w-full"
        role="img"
        aria-label={`Side view of ${bike.name} at ${usedRear.toFixed(0)} mm rear and ${usedFront.toFixed(0)} mm front travel`}>
        <line x1={0} y1={Y(0)} x2={maxX - minX} y2={Y(0)}
          stroke="#3f3f46" strokeWidth={3} />

        {/* full-travel axle + BB positions, so you can see how far there is to go */}
        <g stroke="#fbbf24" strokeWidth={6} strokeDasharray="16 12" fill="none"
          opacity={0.8}>
          <circle cx={X(bottom.rear.x)} cy={Y(bottom.rear.y)} r={52} />
          <circle cx={X(bottom.front.x)} cy={Y(bottom.front.y)} r={52} />
          <circle cx={X(bottom.bb.x)} cy={Y(bottom.bb.y)} r={34} />
        </g>

        <Frame p={top} X={X} Y={Y} stroke="#52525b" width={5} dashed wheels />
        <Frame p={now} X={X} Y={Y} stroke="#e4e4e7" width={7} wheels />
      </svg>

      <div className="mt-2 space-y-2">
        <Slider label="Sweep through travel" unit="%" min={0} max={100}
          value={scrub ?? 0} onChange={(v) => setScrub(v)} />
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[11px] tabular-nums">
          <Stat label="Head angle" from={top.headAngle} to={now.headAngle}
            unit="°" digits={1} />
          <Stat label="BB height" from={top.bbHeight} to={now.bbHeight}
            unit=" mm" digits={0} />
          <span className="text-neutral-500">
            Front <span className="text-neutral-200">{usedFront.toFixed(0)} mm</span>
            {" "}({((usedFront / bike.front_travel_mm) * 100).toFixed(0)}%)
          </span>
          <span className="text-neutral-500">
            Rear <span className="text-neutral-200">{usedRear.toFixed(0)} mm</span>
            {" "}({((usedRear / bike.rear_travel_mm) * 100).toFixed(0)}%)
          </span>
          {lr !== null && (
            <span className="text-neutral-500">
              Leverage <span className="text-sky-300">{lr.toFixed(2)}</span>
            </span>
          )}
          {scrub !== null && (
            <button onClick={() => setScrub(null)}
              className="text-sky-400 hover:text-sky-300">
              back to sag ({frontSagPct}% / {rearSagPct}%)
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function Frame({
  p, X, Y, stroke, width, wheels, dashed,
}: {
  p: Posture; X: (n: number) => number; Y: (n: number) => number;
  stroke: string; width: number; wheels?: boolean; dashed?: boolean;
}) {
  const seg = (a: P, b: P, key: string) => (
    <line key={key} x1={X(a.x)} y1={Y(a.y)} x2={X(b.x)} y2={Y(b.y)} />
  );
  return (
    <g fill="none" strokeLinecap="round"
      strokeDasharray={dashed ? "18 14" : undefined}>
      {wheels && (
        <g stroke={stroke} strokeWidth={width * 0.7} opacity={0.8}>
          <circle cx={X(p.rear.x)} cy={Y(p.rear.y)} r={WHEEL_R} />
          <circle cx={X(p.front.x)} cy={Y(p.front.y)} r={WHEEL_R} />
          <circle cx={X(p.rear.x)} cy={Y(p.rear.y)} r={WHEEL_R - 55}
            opacity={0.5} />
          <circle cx={X(p.front.x)} cy={Y(p.front.y)} r={WHEEL_R - 55}
            opacity={0.5} />
        </g>
      )}
      <g stroke={stroke} strokeWidth={width}>
        {/* front triangle + fork: fixed relative to the rider */}
        {seg(p.bb, p.crown, "dt")}
        {seg(p.crown, p.headTop, "ht")}
        {seg(p.headTop, p.bars, "steerer")}
        {seg(p.bars, p.barEnd, "bar")}
        {seg(p.bb, p.saddle, "st")}
        {seg(p.saddle, p.saddleNose, "saddle")}
        {seg(p.ttJunction, p.headTop, "tt")}
        {seg(p.bb, p.pivot, "pivotlink")}
        {/* fork lowers, along the steering axis */}
        {seg(p.crown, p.front, "fork")}
        {/* swingarm: rotates about the pivot */}
        {seg(p.rear, p.pivot, "cs")}
        {seg(p.rear, p.ssTop, "ss")}
        {seg(p.ssTop, p.pivot, "rocker")}
      </g>
      <g stroke="#34d399" strokeWidth={width * 1.6} opacity={0.9}>
        {seg(p.ssTop, p.shockUpper, "shock")}
      </g>
      <circle cx={X(p.pivot.x)} cy={Y(p.pivot.y)} r={width * 1.4}
        fill={stroke} stroke="none" />
    </g>
  );
}

function Stat({
  label, from, to, unit, digits,
}: {
  label: string; from: number; to: number; unit: string; digits: number;
}) {
  const moved = Math.abs(to - from) >= Math.pow(10, -digits) / 2;
  return (
    <span className="text-neutral-500">
      {label}{" "}
      <span className={moved ? "text-neutral-600 line-through" : "text-neutral-200"}>
        {from.toFixed(digits)}{unit}
      </span>
      {moved && (
        <span className="text-neutral-200"> {to.toFixed(digits)}{unit}</span>
      )}
    </span>
  );
}
