import type { SetupRequest } from "./api";

// Seed config: Caz's Transition Spire (L, low) with Zeb + Super Deluxe.
// Air-spring numbers are the reverse-fitted preset estimates from
// springs_presets.py (the API takes explicit fields, not preset names).
export const defaultSetup: SetupRequest = {
  bike: {
    name: "Transition Spire (LG)",
    wheelbase_mm: 1287,          // LG High
    chainstay_mm: 446,           // LG High
    bb_height_mm: 350,           // LG High
    head_angle_deg: 63.0,        // High (Caz's setting)
    front_travel_mm: 170,
    rear_travel_mm: 170,
    shock_stroke_mm: 65,
    bike_mass_kg: 16.5,
    leverage: { avg: 2.62, progression_pct: 23 },
    geometry_options: [
      { name: "High", head_angle_deg: 63.0, bb_height_mm: 350 },
      { name: "Low", head_angle_deg: 62.5, bb_height_mm: 343 },
    ],
  },
  rider: {
    name: "Caz",
    mass_kg: 80,
    height_mm: 1780,
    cog_height_mm: 1000,
    neutral_bias: 0.42,
  },
  // Token sizes are the real published ones (Zeb 7.5cc, Super Deluxe 3cc),
  // so spacer recommendations come back as fittable token stacks.
  fork_spring: {
    piston_area_mm2: 900,
    chamber_volume_cc: 290,
    stroke_mm: 170,
    pressure_psi: 70,
    spacer_volume_cc: 7.5,
    token_cc: 7.5,
    max_tokens: 4,
  },
  shock_spring: {
    piston_area_mm2: 965,        // calibrated (see springs_presets.py)
    chamber_volume_cc: 300,
    stroke_mm: 65,
    pressure_psi: 190,
    spacer_volume_cc: 0,
    token_cc: 3.0,
    max_tokens: 6,
  },
  gradient_pct: 12,
  front_sag_pct: 18,
  rear_sag_pct: 30,
  // Most riders aim for a range, not a point: 25-35% rear by default.
  sag_window_pct: 5,
  // Counted on Caz's own units. No HSR adjuster on either, so those are null
  // and the engine blends high/low-speed rebound into the one that exists.
  fork_damper: {
    name: "RockShox Charger 2 RC2", hsc: 5, lsc: 15, hsr: null, lsr: 18,
  },
  shock_damper: {
    name: "RockShox Super Deluxe Ultimate RC2T",
    hsc: 5, lsc: 5, hsr: null, lsr: 12,
  },
};
