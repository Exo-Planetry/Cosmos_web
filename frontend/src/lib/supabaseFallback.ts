import { supabase } from '../utils/supabase';
import type { PlanetRecord } from '../types/api';

export interface SupabaseCatalogOverview {
  totalPlanets: number;
  habitableCandidates: number;
  solarSystemBodies: number;
  modelVersions: number;
  molecules: number;
  detectionMethods: number;
  completeness: {
    total_planets: number;
    known_host_star: number;
    known_radius_earth: number;
    known_mass_earth: number;
    known_orbital_period: number;
    known_equilibrium_temp: number;
    known_stellar_flux: number;
  } | null;
  recentModels: Array<{
    id: string;
    name: string;
    status: string;
    version: string;
  }>;
  moleculesList: Array<{
    chemical_formula: string;
    molecule_name: string;
    diagnostic_bands_um: string | null;
  }>;
}

export async function fetchDashboardFromSupabase(): Promise<SupabaseCatalogOverview | null> {
  if (!supabase) return null;

  const [compRes, habRes, solarRes, modelsRes, molRes, methodsRes] = await Promise.all([
    supabase.from('v_catalog_completeness').select('*').maybeSingle(),
    supabase
      .from('planets')
      .select('id', { count: 'exact', head: true })
      .gte('equilibrium_temp_k', 180)
      .lte('equilibrium_temp_k', 320),
    supabase.from('solar_system_bodies').select('body_id', { count: 'exact', head: true }),
    supabase
      .from('model_versions')
      .select('id, model_name, approval_status, version', { count: 'exact' })
      .order('id', { ascending: true })
      .limit(6),
    supabase
      .from('molecules')
      .select('chemical_formula, molecule_name, diagnostic_bands_um')
      .order('chemical_formula', { ascending: true }),
    supabase.from('detection_methods').select('method_key', { count: 'exact', head: true }),
  ]);

  if (
    compRes.error &&
    solarRes.error &&
    modelsRes.error &&
    molRes.error
  ) {
    return null;
  }

  const comp = compRes.data
    ? {
        total_planets: Number(compRes.data.total_planets || 0),
        known_host_star: Number(compRes.data.known_host_star || 0),
        known_radius_earth: Number(compRes.data.known_radius_earth || 0),
        known_mass_earth: Number(compRes.data.known_mass_earth || 0),
        known_orbital_period: Number(compRes.data.known_orbital_period || 0),
        known_equilibrium_temp: Number(compRes.data.known_equilibrium_temp || 0),
        known_stellar_flux: Number(compRes.data.known_stellar_flux || 0),
      }
    : null;

  return {
    totalPlanets: comp?.total_planets ?? 0,
    habitableCandidates: habRes.count ?? 0,
    solarSystemBodies: solarRes.count ?? 0,
    modelVersions: modelsRes.count ?? modelsRes.data?.length ?? 0,
    molecules: molRes.data?.length ?? 0,
    detectionMethods: methodsRes.count ?? 0,
    completeness: comp,
    recentModels: (modelsRes.data || []).map((m) => ({
      id: String(m.id),
      name: String(m.model_name),
      status: String(m.approval_status),
      version: String(m.version),
    })),
    moleculesList: (molRes.data || []).map((m) => ({
      chemical_formula: String(m.chemical_formula),
      molecule_name: String(m.molecule_name),
      diagnostic_bands_um: m.diagnostic_bands_um ? String(m.diagnostic_bands_um) : null,
    })),
  };
}

export async function fetchSolarBodiesFromSupabase() {
  if (!supabase) return null;
  const { data, error } = await supabase
    .from('solar_system_bodies')
    .select(
      'name, mass_earth, radius_earth, density_g_cm3, surface_gravity_m_s2, escape_velocity_km_s, sidereal_rotation_hours, solar_day_hours, known_moons_snapshot, snapshot_date'
    )
    .order('semi_major_axis_au', { ascending: true, nullsFirst: false });
  if (error || !data?.length) return null;
  return data;
}

export async function fetchModelsFromSupabase() {
  if (!supabase) return null;
  const { data, error } = await supabase
    .from('model_versions')
    .select(
      'model_name, version, kind, architecture, dataset_version_label, approval_status, evaluation_metrics_json, scientific_limitations'
    )
    .order('approval_status', { ascending: true })
    .order('model_name', { ascending: true });
  if (error || !data?.length) return null;
  return data.map((r) => {
    let parsed: Record<string, unknown> = {};
    try {
      parsed = JSON.parse(r.evaluation_metrics_json || '{}');
    } catch {
      parsed = {};
    }
    return {
      model_name: String(r.model_name),
      version: String(r.version),
      kind: String(r.kind),
      architecture: r.architecture ? String(r.architecture) : null,
      dataset_version: r.dataset_version_label ? String(r.dataset_version_label) : null,
      approval_status: String(r.approval_status),
      evaluation_metrics: parsed,
      scientific_limitations: r.scientific_limitations ? String(r.scientific_limitations) : null,
    };
  });
}

export async function fetchPlanetsFromSupabase(
  query: string,
  limit: number,
  offset: number
): Promise<{ data: PlanetRecord[]; total: number } | null> {
  if (!supabase) return null;
  let req = supabase
    .from('planets')
    .select(
      'id, name, host_star, radius_earth, mass_earth, orbital_period_days, equilibrium_temp_k, stellar_flux, source',
      { count: 'exact' }
    )
    .order('id', { ascending: true })
    .range(offset, offset + limit - 1);

  if (query.trim()) {
    req = req.ilike('name', `%${query.trim()}%`);
  }

  const { data, error, count } = await req;
  if (error) return null;
  return {
    total: count ?? data?.length ?? 0,
    data: (data || []).map((p) => ({
      db_id: Number(p.id),
      pl_name: String(p.name),
      hostname: p.host_star ? String(p.host_star) : null,
      pl_rade: p.radius_earth,
      pl_masse: p.mass_earth,
      pl_orbper: p.orbital_period_days,
      pl_eqt: p.equilibrium_temp_k,
      pl_insol: p.stellar_flux,
      source: p.source ? String(p.source) : 'Supabase',
    })),
  };
}
