import { useQuery } from "@tanstack/react-query";
import { getSpringPresets, type SpringPreset } from "../api";

// Capture instructions. Kept in the app (not just the README) because you
// read this standing in the garage with the bike, not at a desk.
export function GettingStarted() {
  return (
    <div className="mx-auto max-w-3xl space-y-6 text-sm leading-relaxed">
      <Section title="1. Measure your bias with two scales (start here)">
        <p className="text-neutral-400">
          The single most valuable measurement, and it takes two bathroom
          scales. It replaces the biggest assumption in the model — where your
          weight actually sits — and it's exact, no camera needed.
        </p>
        <Steps items={[
          "Put one scale under the front wheel, one under the rear. Level ground, both scales the same height (shim with a board if needed — a height difference tilts the bike and skews the reading).",
          "Get on, pedals level, hands on the bars. Hold still and have someone read both scales.",
          "Do it three times: attack stance, as far forward as you'd ever get, and as far back as you'd ever get on a steep one.",
          "In Setup Lab → 'Measure bias with scales', pick the position, enter the two numbers and press Measure. Attack sets your springs; the two extremes calibrate the camera.",
        ]} />
        <Note>
          Position changes this more than anything else. Standing neutral and
          attack stance can differ by a tenth of a wheelbase, which is worth
          tens of psi. Attack is what descending setup should be built on.
        </Note>
      </Section>

      <Section title="2. Record a calibration clip">
        <p className="text-neutral-400">
          The camera measures how much you <em>move</em> while riding. To turn
          pixels into a bias number it first needs to see your range. Set the
          camera to H.264 1080p before you start — see step 4.
        </p>
        <Steps items={[
          "Mount the camera as below: stem or bar clamp, centred, tilted up about 15°.",
          "Put the bike on a stand (or have someone hold it).",
          "Record ~20 seconds: hold neutral, then as far forward as you'd ever get, then as far back, and repeat that a couple of times.",
          "Hold each extreme for a second — don't rush the sweep. The forward and back holds should match the extremes you weighed on the scales.",
        ]} />
        <CameraMount />
        <Note>
          Same camera position for the calibration clip and the run. If it
          moves between them, the calibration doesn't transfer.
        </Note>
      </Section>

      <Section title="3. Record your run">
        <Steps items={[
          "Don't touch the camera mount after calibrating.",
          "Ride normally. A single representative descent beats a long mixed ride.",
          "Export a GPX from your watch or camera app if you want the bias trace mapped to the trail.",
          "Back at a computer, open Run Analysis, pick the two clips under 'Calibration clip' and 'Run clip' (plus the GPX if you have one) and press Analyze.",
        ]} />
      </Section>

      <Section title="4. File format">
        <Table rows={[
          ["Container", "MP4"],
          ["Codec", "H.264 — re-encode HEVC/H.265 first (see below)"],
          ["Frame rate", "Anything; sampled down to 10 fps for analysis"],
          ["Resolution", "1080p is plenty — higher just slows it down"],
          ["Length", "Pre-trim to the run itself"],
          ["Size", "500 MB limit per file"],
          ["GPS", "Optional GPX from any source"],
        ]} />
        <p className="mt-2 text-neutral-400">
          Many action cams shoot HEVC, which OpenCV often can't decode. Convert
          first:
        </p>
        <pre className="mt-1 overflow-x-auto rounded bg-neutral-900 p-2 text-xs text-neutral-300">
ffmpeg -i input.mp4 -c:v libx264 -crf 20 -an trimmed.mp4</pre>
      </Section>

      <Section title="5. What each measurement is for">
        <Table rows={[
          ["Two scales", "Attack stance gives your static bias, which sets the F/R load split and so both spring recommendations. Your weighed forward and back extremes replace the camera's assumed range."],
          ["Calibration + run video", "Dynamic bias — the mean and spread of how you move. Mean refines the load split; the spread (σ) drives rebound and low-speed compression."],
          ["A pressure you know works", "Calibrates the spring's piston area so the model's numbers match your bike (Setup Lab → Calibrate)."],
          ["Damper click counts", "Counted fully closed → fully open on your own damper and entered in Setup Lab, so suggestions render as real clicks. They vary by model year, so there's no table to pick from."],
        ]} />
      </Section>

      <TokenReference />

      <Section title="Honest limitations">
        <ul className="list-disc space-y-1 pl-5 text-neutral-400">
          <li>Damper clicks are starting brackets, not dyno-derived truth.</li>
          <li>
            A single camera measures <em>apparent</em> fore-aft movement and
            conflates some vertical bob. The scales don't have that problem —
            which is why they're step 1.
          </li>
          <li>
            Spring pressures depend on piston areas that are estimates until
            you calibrate them against a pressure you know works.
          </li>
        </ul>
      </Section>
    </div>
  );
}

// Where to put the camera. The bias signal is built from apparent shoulder
// width and hip height (vision/bias.py), so the mount has to hold the whole
// torso in frame through the rider's full fore-aft range, and hold still.
function CameraMount() {
  const A = "#f59e0b", N = "#38bdf8", B = "#a78bfa";  // attack / neutral / back
  return (
    <div className="rounded border border-neutral-800 bg-neutral-950/60 p-3">
      {/* min-w keeps the 10px labels above ~9 effective px on a phone; the
          diagram scrolls sideways rather than shrinking to illegible. */}
      <div className="overflow-x-auto">
      <svg viewBox="0 0 420 250" className="w-full min-w-[380px]" role="img"
           aria-label="Side view of a bike with the camera on the stem, tilted
                       up about 15 degrees. Its field of view is a wedge
                       reaching back over the rider, wide enough to hold the
                       hips at the bottom and the shoulders at the top in
                       attack, neutral and rearward positions.">
        <line x1="16" y1="230" x2="404" y2="230" stroke="#404040" />

        {/* bike, side on, front wheel to the right */}
        <g stroke="#525252" strokeWidth="1.6" fill="none">
          <circle cx="96" cy="190" r="40" />
          <circle cx="268" cy="190" r="40" />
          <path d="M96 190 L152 188 L176 128 L96 190 M152 188 L244 132
                   M176 128 L240 116 L248 104 M244 132 L268 190" />
          <path d="M240 106 L258 98" strokeWidth="2.6" />
        </g>

        {/* what the lens sees: hips along the bottom edge, head off the top */}
        <path d="M250 100 L90 140 L170 11 Z" fill={B} fillOpacity="0.10"
              stroke={B} strokeWidth="1.2" strokeDasharray="6 4" />

        {/* camera: on the steering axis, angled up and back at the rider */}
        <g transform="rotate(-17 250 100)">
          <rect x="250" y="90" width="27" height="20" rx="3"
                fill="#7f1d1d" stroke="#ef4444" strokeWidth="1.6" />
          <rect x="243" y="95" width="8" height="10" rx="1.5"
                fill="#171717" stroke="#ef4444" strokeWidth="1.4" />
        </g>

        {/* hips move a long way fore-aft; the arms pin the shoulders to an
            arc around the grips, so those mostly rise and fall */}
        {([["attack", A, 156, 118, 202, 72],
           ["neutral", N, 138, 108, 196, 58],
           ["back", B, 116, 112, 195, 45]] as const).map(
          ([key, c, hx, hy, sx, sy]) => (
            <g key={key} stroke={c} fill="none" strokeLinecap="round">
              <path d={`M${hx} ${hy} L${sx} ${sy}`} strokeWidth="2.6" />
              <path d={`M${sx} ${sy} L250 100`} strokeWidth="1.6"
                    strokeOpacity="0.5" />
              <circle cx={sx + 8} cy={sy - 13} r="9" strokeWidth="1.6" />
            </g>
          ))}

        <g fill="#a3a3a3" fontSize="10" fontFamily="inherit">
          <text x="286" y="74">camera on the stem or bar</text>
          <text x="286" y="87">clamp, tilted up ~15°</text>
          <text x="286" y="100">facing back at you</text>
          <text x="60" y="166" fill={B}>hips ride the bottom edge</text>
          <text x="176" y="10" fill={B}>~60° of vertical FOV</text>
        </g>
      </svg>
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[12px]">
        {([["Attack", A], ["Neutral", N], ["Back", B]] as const).map(
          ([label, c]) => (
            <span key={label} className="flex items-center gap-1.5 text-neutral-400">
              <span className="h-0.5 w-4 rounded" style={{ background: c }} />
              {label}
            </span>
          ))}
      </div>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px] text-neutral-400">
        <li>
          <span className="text-neutral-300">Centre it, near the steering
          axis.</span> A bar-end mount swings a long way every time you turn,
          and that swing looks exactly like you moving fore-aft.
        </li>
        <li>
          <span className="text-neutral-300">Close is good.</span> The signal
          is how much bigger you get as you move forward. At ~60 cm a 15 cm
          shift changes your apparent shoulder width by about a third; at 1.5 m
          it's a tenth of that, and noise wins.
        </li>
        <li>
          <span className="text-neutral-300">Hips at the bottom edge, head can
          leave the top.</span> Shoulders, elbows and hips are the tracked
          points, and your arms pin the shoulders to an arc around the grips —
          so the hips are what actually swing fore-aft. Losing your head costs
          nothing; losing your hips costs the measurement.
        </li>
        <li>
          <span className="text-neutral-300">Rigid mount, no arm.</span> Any
          flex or wobble adds straight into the bias signal — nothing
          downstream can tell it apart from you moving.
        </li>
        <li>
          <span className="text-neutral-300">Turn fisheye off if the camera
          lets you.</span> Heavy barrel distortion changes apparent width with
          where you sit in the frame, not just how far away you are.
        </li>
      </ul>
    </div>
  );
}

// Every fork/shock the model knows, with its real token size and each
// fittable stack — so you can see what "2 tokens" actually means for your part.
function TokenReference() {
  const { data, isError } = useQuery({
    queryKey: ["spring-presets"], queryFn: getSpringPresets,
    staleTime: Infinity,
  });
  return (
    <Section title="Volume spacer / token options by product">
      <p className="text-neutral-400">
        Token volumes are the only component data shipped here, because they're
        the only kind that's published and measurable. Spacers fit in whole
        tokens, so recommendations round to a stack you can actually build.
        Everything else — piston area, chamber volume, damper click counts —
        you enter, since those vary per unit and a shipped guess under a
        product name would read as authoritative when it isn't.
      </p>
      {data ? (
        <>
          <SpringTable title="Forks" springs={data.fork} />
          <SpringTable title="Shocks" springs={data.shock} />
        </>
      ) : (
        <p className="text-neutral-500">
          {isError ? "Couldn't load the token list." : "Loading token list…"}
        </p>
      )}
    </Section>
  );
}

function SpringTable({ title, springs }: {
  title: string; springs: SpringPreset[];
}) {
  return (
    <div className="mt-2">
      <div className="mb-1 text-xs uppercase tracking-wide text-neutral-500">
        {title}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[26rem] text-[13px]">
          <thead className="text-neutral-500">
            <tr className="border-b border-neutral-800">
              <th className="py-1 pr-3 text-left font-normal">Product</th>
              <th className="py-1 pr-3 text-right font-normal">Token</th>
              <th className="py-1 pr-3 text-right font-normal">Max</th>
              <th className="py-1 text-left font-normal">Fittable stacks (cc)</th>
            </tr>
          </thead>
          <tbody>
            {springs.map((s) => (
              <tr key={s.id} className="border-b border-neutral-800/60 last:border-0">
                <td className="py-1 pr-3 text-neutral-300">{s.name}</td>
                <td className="py-1 pr-3 text-right tabular-nums">{s.token_cc}cc</td>
                <td className="py-1 pr-3 text-right tabular-nums">{s.max_tokens}</td>
                <td className="whitespace-nowrap py-1 text-neutral-400 tabular-nums">
                  {s.token_options.map((o) => o.cc).join(" · ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Section({ title, children }: {
  title: string; children: React.ReactNode;
}) {
  return (
    <section className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4">
      <h2 className="mb-2 font-semibold">{title}</h2>
      <div className="space-y-2">{children}</div>
    </section>
  );
}

function Steps({ items }: { items: string[] }) {
  return (
    <ol className="list-decimal space-y-1 pl-5 text-neutral-300">
      {items.map((s, i) => <li key={i}>{s}</li>)}
    </ol>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return (
    <p className="rounded border-l-2 border-sky-700 bg-sky-950/30 px-3 py-1.5 text-[13px] text-sky-200">
      {children}
    </p>
  );
}

function Table({ rows }: { rows: [string, string][] }) {
  return (
    <table className="w-full text-[13px]">
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k} className="border-b border-neutral-800/60 last:border-0">
            <td className="py-1 pr-3 align-top text-neutral-400">{k}</td>
            <td className="py-1 text-neutral-300">{v}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
