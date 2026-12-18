// Client for the FastAPI backend (POST /api/recommend). Request/response
// shapes mirror suspensionlab/api.py.

export interface LeverageIn {
  points?: [number, number][] | null;
  avg?: number | null;
  progression_pct: number;
}

export interface GeometrySetting {
  name: string;         // e.g. "High", "Low", "Mullet"
  head_angle_deg: number;
  bb_height_mm: number;
}

export interface BikeIn {
  name: string;
  wheelbase_mm: number;
  chainstay_mm: number;
  bb_height_mm: number;
  head_angle_deg: number;
  front_travel_mm: number;
  rear_travel_mm: number;
  shock_stroke_mm: number;
  bike_mass_kg: number;
  leverage: LeverageIn;
  // Flip-chip / headset positions. Frontend-only convenience — the API
  // ignores this field (it just reads head_angle_deg / bb_height_mm).
  geometry_options?: GeometrySetting[];
  // Linkage layout, for the side-view sketch only. Recorded and displayed;
  // it drives no math yet. Frontend-only, like geometry_options above.
  suspension_type?: "single-pivot" | "horst" | "vpp" | "dw" | "high-pivot";
  // Pivot locations in mm, origin = the rear contact patch, y up from the
  // ground. Only ever taken off a photo you took of a bike you own — never
  // off a manufacturer's render or geometry diagram. Absent is fine: the
  // sketch falls back to an assumed pivot near the BB.
  pivots?: { main?: [number, number] };
}

export interface RiderIn {
  name: string;
  mass_kg: number;
  height_mm: number;
  cog_height_mm: number;
  neutral_bias: number;
  /** Furthest forward / back, weighed on scales. Calibrate the camera. */
  forward_bias?: number | null;
  back_bias?: number | null;
}

export interface AirIn {
  piston_area_mm2: number;
  chamber_volume_cc: number;
  stroke_mm: number;
  pressure_psi: number;
  spacer_volume_cc: number;
  // Real token size for the part; enables whole-token spacer recommendations.
  token_cc?: number | null;
  max_tokens?: number | null;
}

/** Coil rear. Distinguished from AirIn by its fields, same as the API. */
export interface CoilIn {
  rate_n_per_mm: number;
  stroke_mm: number;
  preload_mm?: number;
}

export interface SetupRequest {
  bike: BikeIn;
  rider: RiderIn;
  fork_spring: AirIn;
  shock_spring: AirIn | CoilIn;
  gradient_pct: number;
  front_sag_pct: number;
  rear_sag_pct: number;
  measured_bias_mean?: number | null;
  measured_bias_std?: number | null;
  // Inline spec. A bare string is a legacy preset id from a saved config
  // and no longer resolves to anything.
  fork_damper?: DamperIn | string | null;
  shock_damper?: DamperIn | string | null;
  /** Nudge damper suggestions using this rider's logged run feedback. */
  use_feedback?: boolean;
  /** Also solve at sag -/+ this many percent, so the answer is a bracket. */
  sag_window_pct?: number;
  /** Garage vs trail; adds `garage` pressures to the response. */
  conditions?: Conditions | null;
  /** Rebound the rider already likes on this bike; saved with the bike. */
  rebound_ref?: ReboundRef | null;
}

/** Clicks from closed, plus the rider weight (null = current) and temp it was set at. */
export interface ReboundRef {
  fork_clicks: number | null;
  shock_clicks: number | null;
  rider_kg: number | null;
  temp_c: number;
}

/** Clicks counted on your own damper, fully closed -> open. null = no adjuster. */
export interface Conditions {
  garage_temp_c: number;
  garage_elev_m: number;
  trail_temp_c: number;
  trail_elev_m: number;
}

export interface DamperIn {
  name: string;
  hsc: number | null;
  lsc: number | null;
  hsr: number | null;
  lsr: number | null;
}

export interface SolvedSetup {
  front_pressure_psi: number | null;
  rear_pressure_psi: number | null;
  rear_coil_lbin: number | null;
  front_load_n: number;
  rear_load_n: number;
  front_sag_mm: number;
  rear_sag_mm: number;
  rear_shock_stroke_at_sag_mm: number;
  notes: string[];
}

export interface DamperSuggestion {
  fork_hsc: number; fork_lsc: number; fork_hsr: number; fork_lsr: number;
  shock_hsc: number; shock_lsc: number; shock_hsr: number; shock_lsr: number;
}

export interface Curves {
  leverage: [number, number][];        // [wheel_travel_mm, leverage_ratio]
  leverage_sag: [number, number];      // sag marker: [travel_mm, lr]
  shock_force: [number, number, number][]; // [stroke_mm, current_N, recommended_N]
}

export interface ShockTokens {
  count: number;
  token_cc: number;
  max_tokens: number | null;
  cc: number;
}

/** The spring at one end of the sag window. */
export interface SagWindowEnd {
  front_sag_pct: number;
  rear_sag_pct: number;
  front_pressure_psi: number | null;
  rear_pressure_psi: number | null;
  rear_coil_lbin: number | null;
}

export interface Recommendation {
  /** Firmer = less sag, softer = more. Null when no window was asked for. */
  sag_window?: { pct: number; firmer: SagWindowEnd; softer: SagWindowEnd } | null;
  /** What to pump in the garage so `setup` holds on the trail. Null without
   *  conditions; rear is null on a coil. */
  garage?: { front_pressure_psi: number; rear_pressure_psi: number | null } | null;
  setup: SolvedSetup;
  dampers: DamperSuggestion;
  damper_clicks: Record<string, string> | null;
  volume_spacers_cc: number;
  shock_tokens: ShockTokens | null;
  rationale: string[];
  curves: Curves;
}

export interface TokenOption { tokens: number; cc: number }

/** Token sizes only — piston area and chamber volume are not shipped. */
export interface SpringPreset {
  id: string;
  name: string;
  token_cc: number;
  max_tokens: number;
  token_options: TokenOption[];
}

export async function getSpringPresets(): Promise<{
  fork: SpringPreset[]; shock: SpringPreset[];
}> {
  const res = await fetch("/api/spring-presets");
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function recommend(req: SetupRequest): Promise<Recommendation> {
  const res = await fetch("/api/recommend", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export interface JobResult {
  bias_mean: number;
  bias_std: number;
  bias: [number, number][]; // [t_seconds, bias_fraction]
  sections?: { section: number; mean: number; std: number }[];
  track?: [number, number, number][]; // [lon, lat, bias] when GPX provided
}

export interface Job {
  id: string;
  status: "queued" | "running" | "done" | "error";
  frames_done: number;
  frames_total: number;
  created_at: number;
  rider_id: string | null;
  result: JobResult | null;
  error: string | null;
}

export async function analyzeVideo(
  form: FormData,
): Promise<{ job_id: string; status: string }> {
  const res = await fetch("/api/analyze-video", { method: "POST", body: form });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function getJob(id: string): Promise<Job> {
  const res = await fetch(`/api/jobs/${id}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export interface RunRow {
  id: string;
  created_at: number;
  bike_name: string;
  rider_name: string;
  front_psi: number | null;
  rear_psi: number | null;
  spacers_cc: number | null;
  bias_mean: number | null;
  bias_std: number | null;
  note: string;
  tags: string[];
}

/** Where the rider left each adjuster, in clicks from fully closed. Same four
 *  circuits as DamperIn, but which click it's *on*, not how many it has. */
export interface ActualClicks {
  name: string;
  hsc: number | null; lsc: number | null;
  hsr: number | null; lsr: number | null;
}

/** What the rider actually dialed in — as opposed to what was recommended. */
export interface RunActual {
  front_psi?: number | null;
  rear_psi?: number | null;
  spacers_cc?: number | null;
  fork_damper?: ActualClicks | null;
  shock_damper?: ActualClicks | null;
  note?: string;
}

/** A lap-button press from a head unit's activity export. */
export interface Lap {
  index: number;
  start_time: string | null;
  offset_s: number | null;
  elapsed_s: number | null;
  distance_m: number | null;
}

export interface RunDetail extends RunRow {
  settings: SetupRequest;
  result: Recommendation;
  actual: RunActual;
  laps: Lap[];
  activity_start: number | null;
  bike_id: string | null;
}

export interface RunPayload {
  bike_name: string;
  rider_name: string;
  settings: SetupRequest;
  result: Recommendation;
  bias_mean: number | null;
  bias_std: number | null;
  note: string;
  tags: string[];
  // The *_name strings stay alongside these: they record what the bike was
  // called at the time, so deleting a bike doesn't blank out the history.
  bike_id?: string | null;
  rider_id?: string | null;
}

export async function createRun(payload: RunPayload): Promise<{ id: string }> {
  const res = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function listRuns(): Promise<RunRow[]> {
  const res = await fetch("/api/runs");
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function getRun(id: string): Promise<RunDetail> {
  const res = await fetch(`/api/runs/${id}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function setRunActual(id: string, actual: RunActual):
    Promise<RunDetail> {
  const res = await fetch(`/api/runs/${id}/actual`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(actual),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

/** Attach lap markers from a head unit's TCX export. GPX has no lap element,
 *  so the API rejects one with a message saying as much. */
export async function uploadActivity(id: string, file: File):
    Promise<{ laps: Lap[]; activity_start: number }> {
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(`/api/runs/${id}/activity`, { method: "POST", body });
  if (!res.ok) {
    // Picking the wrong export is the likely mistake here, so surface the
    // API's explanation rather than the raw JSON envelope.
    const text = await res.text();
    let detail = text;
    try { detail = JSON.parse(text).detail ?? text; } catch { /* not JSON */ }
    throw new Error(detail);
  }
  return res.json();
}

export async function deleteRun(id: string): Promise<void> {
  const res = await fetch(`/api/runs/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
}

export interface ScalesResult {
  bias: number;
  rider_mass_kg: number;
  front_fraction: number;
  total_kg: number;
  /** Non-fatal sanity notes (wrong unit, swapped scales, bad bike mass). */
  warnings: string[];
}

export async function measureScales(
  body: { bike: BikeIn; front_kg: number; rear_kg: number },
): Promise<ScalesResult> {
  const res = await fetch("/api/scales", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export interface RiderProfile {
  id: string;
  created_at: number;
  name: string;
  mass_kg: number;
  height_mm: number;
  cog_height_mm: number;
  neutral_bias: number;
  forward_bias: number | null;
  back_bias: number | null;
  bias_mean: number | null;
  bias_std: number | null;
  bias_source: string | null;
}

export async function saveRider(r: RiderIn): Promise<{ id: string }> {
  const res = await fetch("/api/riders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(r),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function listRiders(): Promise<RiderProfile[]> {
  const res = await fetch("/api/riders");
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function setRiderBias(
  id: string, bias_mean: number, bias_std: number,
): Promise<RiderProfile> {
  const res = await fetch(`/api/riders/${id}/bias`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ bias_mean, bias_std }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

/** Patch rider stats — including neutral_bias, the static baseline. */
export async function updateRider(
  id: string, patch: Partial<Pick<RiderProfile,
    "name" | "mass_kg" | "height_mm" | "cog_height_mm" | "neutral_bias"
    | "forward_bias" | "back_bias">>,
): Promise<RiderProfile> {
  const res = await fetch(`/api/riders/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function deleteRider(id: string): Promise<void> {
  const res = await fetch(`/api/riders/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
}

/** Phase 3 transfer: apply a rider's profile to a saved bike. */
export async function transferToBike(
  riderId: string, bikeId: string,
): Promise<{ config: SetupRequest; recommendation: Recommendation; transferred_bias: number | null }> {
  const res = await fetch(`/api/riders/${riderId}/apply/${bikeId}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export interface CalibrationResult {
  known_pressure_psi?: number;
  pressure_before_psi?: number;
  current_area_mm2?: number;
  calibrated_area_mm2?: number;
  area_change_pct?: number;
  error?: string;
}

export async function calibrate(
  req: SetupRequest & { fork_psi?: number | null; shock_psi?: number | null },
): Promise<{ fork?: CalibrationResult; shock?: CalibrationResult }> {
  const res = await fetch("/api/calibrate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export interface BikeRow {
  id: string;
  created_at: number;
  name: string;
  front_travel_mm: number | null;
  rear_travel_mm: number | null;
  fork_damper: string | null;
  shock_damper: string | null;
}

export interface BikeDetail extends BikeRow {
  config: SetupRequest;
}

export async function saveBike(name: string, config: SetupRequest): Promise<{ id: string }> {
  const res = await fetch("/api/bikes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, config }),
  });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function listBikes(): Promise<BikeRow[]> {
  const res = await fetch("/api/bikes");
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function getBike(id: string): Promise<BikeDetail> {
  const res = await fetch(`/api/bikes/${id}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}

export async function deleteBike(id: string): Promise<void> {
  const res = await fetch(`/api/bikes/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
}

/**
 * A shipped bike from the library — frame data only. Springs and dampers are
 * still yours to enter. `progression_source` is "estimate"/"default" when
 * nobody has checked the leverage against a real curve; show that.
 */
export interface BikeLibraryEntry {
  slug: string;
  name: string;
  brand: string;
  years: [number, number];
  size: string;
  wheelbase_mm: number;
  chainstay_mm: number;
  bb_height_mm: number;
  head_angle_deg: number;
  front_travel_mm: number;
  rear_travel_mm: number;
  shock_stroke_mm: number;
  /** Claimed build weight where the brand publishes one. Wrong for your
   *  build either way — the Setup Lab field is editable. */
  bike_mass_kg: number | null;
  suspension_type: string;
  progression_pct: number;
  progression_source: string;
  source: string;
  avg_lr: number;
}

export async function listBikeLibrary(): Promise<BikeLibraryEntry[]> {
  const res = await fetch("/api/bike-library");
  if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
  return res.json();
}
