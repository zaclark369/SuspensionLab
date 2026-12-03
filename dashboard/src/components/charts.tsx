import {
  Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
  ReferenceDot, ReferenceLine, ReferenceArea, CartesianGrid, Legend,
  ScatterChart, Scatter, Cell, ZAxis,
} from "recharts";
import type { Curves } from "../api";

// Bias → color: diverging around neutral (0.42). Rearward = blue, forward =
// amber. Lets the run route read as "where am I off-balance".
export function biasColor(bias: number): string {
  const lerp = (a: number[], b: number[], t: number) =>
    `rgb(${a.map((c, i) => Math.round(c + (b[i] - c) * t)).join(",")})`;
  const blue = [56, 189, 248], gray = [113, 113, 122], amber = [251, 191, 36];
  if (bias <= 0.42) return lerp(blue, gray, Math.min((bias - 0.30) / 0.12, 1));
  return lerp(gray, amber, Math.min((bias - 0.42) / 0.12, 1));
}

const axis = { stroke: "#71717a", fontSize: 11 };
const grid = "#27272a";

// Charts render curve sample points computed server-side (the real physics).
// No client-side physics: every curve comes from the API.

export function LeverageChart({ curves }: { curves?: Curves }) {
  const data = (curves?.leverage ?? []).map(([travel, lr]) => ({ travel, lr }));
  const [sagTravel, sagLr] = curves?.leverage_sag ?? [0, 0];
  const maxTravel = data.length ? data[data.length - 1].travel : 0;
  return (
    <ChartFrame title="Leverage ratio vs wheel travel">
      <LineChart data={data}>
        <CartesianGrid stroke={grid} />
        <XAxis dataKey="travel" {...axis} unit="mm"
          type="number" domain={[0, maxTravel]} />
        <YAxis {...axis} width={38} domain={["auto", "auto"]} />
        <Tooltip contentStyle={tooltip} />
        <Line dataKey="lr" stroke="#38bdf8" dot={false} strokeWidth={2}
          isAnimationActive={false} />
        {curves && (
          <ReferenceDot x={sagTravel} y={sagLr} r={4} fill="#fbbf24"
            stroke="none" />
        )}
      </LineChart>
    </ChartFrame>
  );
}

export function SpringForceChart({
  title, curves,
}: {
  title: string; curves?: Curves;
}) {
  const data = (curves?.shock_force ?? []).map(([stroke, current, recommended]) =>
    ({ stroke, current, recommended }));
  return (
    <ChartFrame title={title}>
      <LineChart data={data}>
        <CartesianGrid stroke={grid} />
        <XAxis dataKey="stroke" {...axis} unit="mm" type="number" />
        <YAxis {...axis} width={44} unit="N" />
        <Tooltip contentStyle={tooltip} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Line dataKey="current" stroke="#a1a1aa" dot={false} strokeWidth={2}
          isAnimationActive={false} />
        <Line dataKey="recommended" stroke="#34d399" dot={false}
          strokeWidth={2} isAnimationActive={false} />
      </LineChart>
    </ChartFrame>
  );
}

export function BiasChart({
  bias, mean, std,
}: {
  bias: [number, number][]; mean: number; std: number;
}) {
  const data = bias.map(([t, b]) => ({ t: +t.toFixed(2), bias: b }));
  return (
    <ChartFrame title="Fore-aft bias over run (mean ± σ)">
      <LineChart data={data}>
        <CartesianGrid stroke={grid} />
        <XAxis dataKey="t" {...axis} unit="s" type="number" />
        <YAxis {...axis} width={44} domain={["auto", "auto"]}
          tickFormatter={(v) => v.toFixed(2)} />
        <Tooltip contentStyle={tooltip}
          formatter={(v: number) => v.toFixed(3)} />
        <ReferenceArea y1={mean - std} y2={mean + std} fill="#38bdf8"
          fillOpacity={0.12} stroke="none" />
        <ReferenceLine y={mean} stroke="#fbbf24" strokeDasharray="4 3" />
        <Line dataKey="bias" stroke="#38bdf8" dot={false} strokeWidth={1.5}
          isAnimationActive={false} />
      </LineChart>
    </ChartFrame>
  );
}

export function BiasTrack({ track }: { track: [number, number, number][] }) {
  const data = track.map(([lon, lat, bias]) => ({ lon, lat, bias }));
  return (
    <ChartFrame title="Run route — colored by fore-aft bias (blue = rear, amber = forward)">
      <ScatterChart>
        <XAxis dataKey="lon" type="number" domain={["auto", "auto"]} hide />
        <YAxis dataKey="lat" type="number" domain={["auto", "auto"]} hide />
        <ZAxis range={[16, 16]} />
        <Tooltip contentStyle={tooltip} cursor={{ strokeDasharray: "3 3" }}
          formatter={(v: number, n: string) => n === "bias" ? v.toFixed(3) : v.toFixed(5)} />
        <Scatter data={data} isAnimationActive={false}>
          {data.map((p, i) => <Cell key={i} fill={biasColor(p.bias)} />)}
        </Scatter>
      </ScatterChart>
    </ChartFrame>
  );
}

const tooltip = {
  background: "#18181b", border: "1px solid #3f3f46", borderRadius: 6,
  fontSize: 12,
};

function ChartFrame({ title, children }: {
  title: string; children: React.ReactElement;
}) {
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-xs font-medium text-neutral-400">{title}</div>
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </div>
    </div>
  );
}
