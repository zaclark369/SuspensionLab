import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { analyzeVideo, getJob, type RiderIn } from "../api";
import { BiasChart, BiasTrack } from "./charts";
import { SaveToRider } from "./SaveToRider";

// Upload a calibration clip and a run (+ optional GPX), process in the
// background, poll for progress, show the bias trace.

export function RunAnalysis({
  rider, onUseBias,
}: {
  rider: RiderIn; onUseBias: (mean: number, std: number) => void;
}) {
  const [run, setRun] = useState<File | null>(null);
  const [calibration, setCalibration] = useState<File | null>(null);
  const [gpx, setGpx] = useState<File | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string>();
  const [uploading, setUploading] = useState(false);

  const { data: job, error: jobError } = useQuery({
    queryKey: ["job", jobId],
    queryFn: () => getJob(jobId as string),
    enabled: !!jobId,
    // Poll while the job is in flight; stop once it's done or errored. Keep
    // polling even if the tab isn't focused — a long job shouldn't stall
    // because the rider switched away.
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s === "queued" || s === "running" ? 800 : false;
    },
    refetchIntervalInBackground: true,
  });

  const running = job?.status === "queued" || job?.status === "running";
  // The clips can be 500 MB each, so the upload itself is a wait. Count it as
  // busy or the button stays live and a second press starts a second job.
  const busy = uploading || running;
  const canSubmit = run && calibration && !busy;

  async function submit() {
    if (!run || !calibration) return;
    setSubmitError(undefined);
    const form = new FormData();
    form.append("run", run);
    form.append("calibration", calibration);
    if (gpx) form.append("gpx", gpx);
    form.append("neutral_bias", String(rider.neutral_bias));
    // Weighed extremes replace the camera's assumed 0.55 / 0.25 range.
    if (rider.forward_bias != null && rider.back_bias != null) {
      form.append("forward_bias", String(rider.forward_bias));
      form.append("back_bias", String(rider.back_bias));
    }
    form.append("sample_fps", "10");
    setUploading(true);
    try {
      const { job_id } = await analyzeVideo(form);
      setJobId(job_id);
    } catch (e) {
      setSubmitError(String((e as Error).message));
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
      {/* Upload */}
      <div className="space-y-3 rounded-lg border border-neutral-800 bg-neutral-900/50 p-4">
        <FileField label="Calibration clip (fwd/back holds)" file={calibration}
          onChange={setCalibration} />
        <FileField label="Run clip" file={run} onChange={setRun} />
        <FileField label="GPX (optional)" file={gpx} onChange={setGpx}
          accept=".gpx" />
        <p className="text-[11px] text-neutral-600">
          Pre-trim clips and re-encode to H.264 (`ffmpeg -c:v libx264`) if your
          camera shoots HEVC.
        </p>
        <button onClick={submit} disabled={!canSubmit}
          className="w-full rounded bg-sky-600 px-3 py-1.5 text-sm font-medium text-white disabled:cursor-not-allowed disabled:bg-neutral-700">
          {uploading ? "Uploading…" : running ? "Analyzing…" : "Analyze"}
        </button>
        {submitError && <p className="text-xs text-red-400">{submitError}</p>}
      </div>

      {/* Results */}
      <div className="space-y-3">
        {!jobId && !uploading && (
          <p className="text-sm text-neutral-500">
            Upload a calibration clip and a run clip to start. MP4/H.264,
            pre-trimmed, 500 MB max — see Getting Started for how to film them.
          </p>
        )}
        {/* Between submit and the first poll — including while react-query has
            the poll paused because the connection dropped — there is no job
            object yet, and without this the pane looks like nothing happened. */}
        {(uploading || (jobId && !job && !jobError)) && (
          <p className="text-sm text-neutral-400">
            {uploading ? "Uploading clips…" : "Waiting for the job…"}
          </p>
        )}
        {/* The job GET can fail on its own (API restarted, job swept). Without
            this the page just falls back to the empty state and the rider
            thinks the button did nothing. */}
        {jobError && (
          <p className="text-sm text-red-400">
            Lost contact with the job: {(jobError as Error).message}
          </p>
        )}
        {job && running && (
          <Progress done={job.frames_done} total={job.frames_total}
            status={job.status} />
        )}
        {job?.status === "error" && (
          <p className="text-sm text-red-400">Analysis failed: {job.error}</p>
        )}
        {job?.status === "done" && job.result && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-neutral-800 bg-neutral-900/50 px-4 py-2 text-sm">
              <span>
                mean bias <b className="tabular-nums">{job.result.bias_mean.toFixed(3)}</b>
                {" · "}σ <b className="tabular-nums">{job.result.bias_std.toFixed(3)}</b>
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => onUseBias(job.result!.bias_mean, job.result!.bias_std)}
                  className="rounded bg-emerald-600 px-2.5 py-2 text-xs font-medium text-white">
                  Use in Setup Lab
                </button>
                <div className="w-56 max-w-full">
                  {/* Persist to a rider, or this run's bias is one-shot. */}
                  <SaveToRider kind="dynamic" bias={job.result.bias_mean}
                    std={job.result.bias_std} />
                </div>
              </div>
            </div>
            <BiasChart bias={job.result.bias} mean={job.result.bias_mean}
              std={job.result.bias_std} />
            {job.result.track && <BiasTrack track={job.result.track} />}
            {job.result.sections && <SectionTable sections={job.result.sections} />}
          </>
        )}
      </div>
    </div>
  );
}

function FileField({
  label, file, onChange, accept = "video/*",
}: {
  label: string; file: File | null; onChange: (f: File | null) => void;
  accept?: string;
}) {
  return (
    <label className="block">
      <span className="text-xs text-neutral-400">{label}</span>
      <input type="file" accept={accept}
        onChange={(e) => onChange(e.target.files?.[0] ?? null)}
        className="mt-1 block w-full text-xs text-neutral-400 file:mr-2 file:rounded file:border-0 file:bg-neutral-800 file:px-3 file:py-2 file:text-neutral-200" />
      {file && (
        <span className="block break-all text-[11px] text-neutral-600">
          {file.name} · {(file.size / 1e6).toFixed(1)} MB
        </span>
      )}
    </label>
  );
}

function Progress({ done, total, status }: {
  done: number; total: number; status: string;
}) {
  const pct = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-4">
      <div className="mb-1 flex justify-between text-xs text-neutral-400">
        <span>{status === "queued" ? "Queued…" : "Processing…"}</span>
        <span className="tabular-nums">
          {total > 0 ? `${done}/${total} frames (${pct}%)` : ""}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded bg-neutral-800">
        <div className="h-full bg-sky-500 transition-all"
          style={{ width: `${total > 0 ? pct : 15}%` }} />
      </div>
    </div>
  );
}

function SectionTable({ sections }: {
  sections: { section: number; mean: number; std: number }[];
}) {
  return (
    <div className="rounded-lg border border-neutral-800 bg-neutral-900/50 p-3">
      <div className="mb-2 text-xs font-medium text-neutral-400">
        Bias by run quartile
      </div>
      <table className="w-full text-xs tabular-nums">
        <thead className="text-neutral-500">
          <tr><th className="text-left font-normal">Section</th>
            <th className="text-right font-normal">mean</th>
            <th className="text-right font-normal">σ</th></tr>
        </thead>
        <tbody>
          {sections.map((s) => (
            <tr key={s.section} className="border-t border-neutral-800/60">
              <td className="py-0.5">Q{s.section}</td>
              <td className="text-right">{s.mean.toFixed(3)}</td>
              <td className="text-right">{s.std.toFixed(3)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
