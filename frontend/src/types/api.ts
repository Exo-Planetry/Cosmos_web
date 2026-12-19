export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  role: string;
}

export interface AuthResponse {
  status?: string;
  token?: string;
  user_id?: string;
  user?: AuthUser;
  detail?: string;
}

export interface PlanetRecord {
  db_id?: number;
  pl_name: string;
  hostname?: string | null;
  disc_year?: number | string | null;
  discoverymethod?: string | null;
  pl_masse?: number | string | null;
  pl_rade?: number | string | null;
  pl_orbper?: number | string | null;
  pl_eqt?: number | string | null;
  pl_insol?: number | string | null;
  sy_dist?: number | string | null;
  st_teff?: number | string | null;
  esi_score?: number | null;
  hz_class?: string | null;
  source?: string;
}

export interface ApodResponse {
  status: string;
  source?: string;
  title: string;
  date: string;
  explanation: string;
  url: string;
  hdurl?: string;
  media_type?: string;
  copyright?: string;
}

export interface NasaImageItem {
  nasa_id: string;
  title: string;
  description: string;
  date_created: string;
  center: string;
  thumb_url: string;
}

export interface TessCandidateRecord {
  id: number;
  toi: string;
  tid?: string | null;
  pl_name?: string | null;
  disposition?: string | null;
  orbital_period_days?: number | null;
  radius_earth?: number | null;
  equilibrium_temp_k?: number | null;
  stellar_flux?: number | null;
  transit_depth_ppm?: number | null;
  stellar_teff_k?: number | null;
  esi_score?: number | null;
  hz_class?: string | null;
  fetched_at?: string | null;
}

export interface NeoApproach {
  designation: string;
  close_approach_date: string;
  distance_au: number | null;
  velocity_km_s: number | null;
  abs_magnitude_h: number | null;
}

export interface FireballEvent {
  date: string;
  energy_j_e10: number | null;
  impact_energy_kt: number | null;
  lat?: string | null;
  lat_dir?: string | null;
  lon?: string | null;
  lon_dir?: string | null;
  altitude_km: number | null;
  velocity_km_s: number | null;
}

export interface EonetEvent {
  id: string;
  title: string;
  categories: string[];
  date: string;
  link?: string;
}

export interface IssPosition {
  status: string;
  source?: string;
  timestamp?: number;
  latitude?: number | null;
  longitude?: number | null;
}

export interface TransitCurvePoint {
  position_pct: number;
  x_rstar: number;
  flux: number;
  dip_percent: number;
}

export interface TransitSimResponse {
  rp_rs: number;
  impact_param: number;
  u1: number;
  u2: number;
  current_position_pct: number;
  current_x_rstar: number;
  current_flux: number;
  geometric_depth_percent: number;
  max_depth_percent: number;
  max_depth_ppm: number;
  curve: TransitCurvePoint[];
  note: string;
}

export interface HZCalcResponse {
  model: string;
  stellar_teff_k: number;
  luminosity_solar: number;
  flux_limits_seff: {
    recent_venus: number;
    runaway_greenhouse: number;
    maximum_greenhouse: number;
    early_mars: number;
  };
  optimistic_inner_au: number;
  conservative_inner_au: number;
  conservative_outer_au: number;
  optimistic_outer_au: number;
}

export interface PlanetsResponse {
  status: string;
  data: PlanetRecord[];
  total?: number;
  limit?: number;
  offset?: number;
  message?: string;
}

export interface TargetLookupResponse {
  status: string;
  source?: string;
  data?: PlanetRecord;
  message?: string;
}

export interface RecentAnalysisItem {
  id: string;
  target_name: string;
  score: number;
  label: string;
  created_at: string;
}

export interface AnalyticsSummary {
  total_planets: number;
  habitable_candidates: number;
  total_analyses: number;
  average_candidate_score: number;
  saved_targets: number;
  recent: RecentAnalysisItem[];
}

export interface PipelineProperties {
  radius_earth: number | null;
  mass_earth: number | null;
  density: number | null;
  equilibrium_temperature_k: number | null;
}

export interface PipelineValidation {
  validated: boolean;
  false_positive_prob: number;
  anomaly_score: number;
  multi_planet_system: boolean;
}

export interface HabitabilityData {
  status: string;
  score: number;
  stellar_flux_earth?: number | null;
  in_conservative_hz?: boolean;
  in_optimistic_hz?: boolean;
  is_tidally_locked?: boolean;
  retains_water_atmosphere?: boolean;
  surface_liquid_water_potential?: boolean;
}

export interface PipelineResult {
  status?: string;
  analysis_id?: string;
  target: string;
  target_name?: string;
  method: string;
  properties: PipelineProperties | null;
  physics_cgs?: {
    density_g_cm3?: number;
    surface_gravity_m_s2?: number;
    escape_velocity_km_s?: number;
    semi_major_axis_au?: number;
  };
  special_outputs?: Record<string, unknown>;
  validation?: PipelineValidation;
  habitability: HabitabilityData | null;
  provenance?: {
    analysis_id?: string;
    public_token?: string;
    pipeline_version?: string;
    timestamp_utc?: string;
  };
}

export interface SolarSystemApiPlanet {
  name: string;
  mass_earth: number;
  radius_earth: number;
  orbital_period_days: number;
  temperature_k: number;
  physics: {
    density_g_cm3?: number;
    surface_gravity_m_s2?: number;
    escape_velocity_km_s?: number;
    semi_major_axis_au?: number;
  };
}
