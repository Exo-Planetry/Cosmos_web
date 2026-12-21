import { useEffect, useState } from 'react';
import { Globe2, Moon, Orbit, Search, Sparkles, X } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { fetchSolarBodiesFromSupabase } from '../lib/supabaseFallback';
import { formatNum } from '../lib/format';
import ImageFallback from '../components/common/ImageFallback';

interface PlanetCardData {
  name: string;
  type: 'Terrestrial' | 'Gas Giant' | 'Ice Giant' | 'Dwarf Planet';
  mass: number;
  radius: number;
  dist: number;
  moons: number;
  desc: string;
  moonDetails: string;
  temp: string;
  atmosphere: string;
  gravity: string;
  densityGCm3?: number;
  escapeVelocityKmS?: number;
  siderealRotationHours?: number | null;
  solarDayHours?: number | null;
  snapshotDate?: string | null;
}

const SOLAR_SYSTEM: PlanetCardData[] = [
  { name: 'Mercury', type: 'Terrestrial', mass: 0.055, radius: 0.383, dist: 0.39, moons: 0, desc: 'Smallest and innermost planet.', moonDetails: '', temp: '167°C (mean)', atmosphere: 'Virtually None', gravity: '3.7 m/s²' },
  { name: 'Venus', type: 'Terrestrial', mass: 0.815, radius: 0.949, dist: 0.72, moons: 0, desc: 'Thick, supercritical greenhouse atmosphere.', moonDetails: '', temp: '464°C', atmosphere: 'Carbon Dioxide, Nitrogen', gravity: '8.87 m/s²' },
  { name: 'Earth', type: 'Terrestrial', mass: 1.0, radius: 1.0, dist: 1.0, moons: 1, desc: 'Our home planet, supports liquid water and life.', moonDetails: 'Moon (Luna)', temp: '15°C', atmosphere: 'Nitrogen, Oxygen', gravity: '9.81 m/s²' },
  { name: 'Mars', type: 'Terrestrial', mass: 0.107, radius: 0.532, dist: 1.52, moons: 2, desc: 'The Red Planet with polar ice caps.', moonDetails: 'Phobos, Deimos', temp: '-65°C', atmosphere: 'Carbon Dioxide', gravity: '3.71 m/s²' },
  { name: 'Jupiter', type: 'Gas Giant', mass: 317.8, radius: 11.21, dist: 5.2, moons: 95, desc: 'Largest planet in the Solar System.', moonDetails: 'Io, Europa, Ganymede, Callisto', temp: '-110°C', atmosphere: 'Hydrogen, Helium', gravity: '24.79 m/s²' },
  { name: 'Saturn', type: 'Gas Giant', mass: 95.2, radius: 9.45, dist: 9.58, moons: 146, desc: 'Famous for its expansive icy ring system.', moonDetails: 'Titan, Enceladus, Mimas, Rhea', temp: '-140°C', atmosphere: 'Hydrogen, Helium', gravity: '10.44 m/s²' },
  { name: 'Uranus', type: 'Ice Giant', mass: 14.5, radius: 4.01, dist: 19.2, moons: 28, desc: 'Rotates sideways at a 98° axial tilt.', moonDetails: 'Titania, Oberon, Umbriel, Ariel', temp: '-195°C', atmosphere: 'Hydrogen, Helium, Methane', gravity: '8.69 m/s²' },
  { name: 'Neptune', type: 'Ice Giant', mass: 17.1, radius: 3.88, dist: 30.0, moons: 16, desc: 'Dark, cold, and whipped by supersonic winds.', moonDetails: 'Triton, Proteus, Nereid', temp: '-200°C', atmosphere: 'Hydrogen, Helium, Methane', gravity: '11.15 m/s²' },
  { name: 'Pluto', type: 'Dwarf Planet', mass: 0.00218, radius: 0.186, dist: 39.48, moons: 5, desc: 'Iconic dwarf planet in the Kuiper Belt.', moonDetails: 'Charon, Nix, Hydra, Kerberos, Styx', temp: '-225°C', atmosphere: 'Nitrogen, Methane', gravity: '0.62 m/s²' },
];

const getTypeClasses = (type: PlanetCardData['type']) => {
  switch (type) {
    case 'Gas Giant':
      return { badge: 'bg-orange-500/15 text-orange-600 dark:text-orange-400', icon: 'text-orange-500' };
    case 'Ice Giant':
      return { badge: 'bg-blue-500/15 text-blue-600 dark:text-blue-400', icon: 'text-blue-500' };
    case 'Dwarf Planet':
      return { badge: 'bg-violet-500/15 text-violet-600 dark:text-violet-400', icon: 'text-violet-500' };
    default:
      return { badge: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400', icon: 'text-emerald-500' };
  }
};

const SolarSystem = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [planets, setPlanets] = useState<PlanetCardData[]>(SOLAR_SYSTEM);
  const [selectedPlanet, setSelectedPlanet] = useState<PlanetCardData | null>(null);
  const [planetImageUrl, setPlanetImageUrl] = useState<string>('');
  const [ephemerisExcerpt, setEphemerisExcerpt] = useState<string>('');

  useEffect(() => {
    const controller = new AbortController();
    const applyBodies = (
      rows: Array<{
        name: string;
        mass_earth?: number | null;
        radius_earth?: number | null;
        density_g_cm3?: number | null;
        surface_gravity_m_s2?: number | null;
        escape_velocity_km_s?: number | null;
        sidereal_rotation_hours?: number | null;
        solar_day_hours?: number | null;
        known_moons_snapshot?: number;
        snapshot_date?: string | null;
      }>
    ) => {
      const byName = new Map(rows.map((p) => [p.name.toLowerCase(), p]));
      setPlanets(
        SOLAR_SYSTEM.map((local) => {
          const live = byName.get(local.name.toLowerCase());
          if (!live) return local;
          return {
            ...local,
            mass: live.mass_earth ?? local.mass,
            radius: live.radius_earth ?? local.radius,
            moons: live.known_moons_snapshot ?? local.moons,
            densityGCm3: live.density_g_cm3 ?? local.densityGCm3,
            escapeVelocityKmS: live.escape_velocity_km_s ?? local.escapeVelocityKmS,
            siderealRotationHours: live.sidereal_rotation_hours ?? null,
            solarDayHours: live.solar_day_hours ?? null,
            snapshotDate: live.snapshot_date ?? null,
            gravity:
              live.surface_gravity_m_s2 != null
                ? `${live.surface_gravity_m_s2.toFixed(2)} m/s²`
                : local.gravity,
          };
        })
      );
    };

    apiFetch<{
      data?: Array<{
        name: string;
        mass_earth?: number | null;
        radius_earth?: number | null;
        density_g_cm3?: number | null;
        surface_gravity_m_s2?: number | null;
        escape_velocity_km_s?: number | null;
        sidereal_rotation_hours?: number | null;
        solar_day_hours?: number | null;
        known_moons_snapshot?: number;
        snapshot_date?: string | null;
      }>;
    }>('/api/v1/solar-system/bodies', { signal: controller.signal })
      .then((res) => {
        if (res.data?.length) applyBodies(res.data);
      })
      .catch(async () => {
        const sbRows = await fetchSolarBodiesFromSupabase();
        if (sbRows?.length) applyBodies(sbRows);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedPlanet) {
      setPlanetImageUrl('');
      setEphemerisExcerpt('');
      return;
    }
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedPlanet(null);
    };
    window.addEventListener('keydown', onKeyDown);

    const controller = new AbortController();
    apiFetch<{ items?: Array<{ thumb_url?: string }> }>(
      `/api/space/images?q=${encodeURIComponent(selectedPlanet.name + ' planet nasa')}&limit=1`,
      { signal: controller.signal }
    )
      .then((res) => setPlanetImageUrl(res.items?.[0]?.thumb_url || ''))
      .catch(() => setPlanetImageUrl(''));

    apiFetch<{ vector_excerpt?: string }>(
      `/api/space/horizons/${encodeURIComponent(selectedPlanet.name)}`,
      { signal: controller.signal }
    )
      .then((res) => setEphemerisExcerpt(res.vector_excerpt || ''))
      .catch(() => setEphemerisExcerpt(''));

    return () => {
      controller.abort();
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [selectedPlanet]);

  const filteredPlanets = planets.filter((p) =>
    p.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    p.type.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Solar System</h1>
            <p className="text-muted-foreground mt-1">
              Explore our local planetary neighborhood enriched with derived physics.
            </p>
          </div>
          <div className="relative w-full md:w-64">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <input
              type="search"
              aria-label="Search Solar System bodies"
              placeholder="Search planets..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full h-9 rounded-lg border border-border bg-muted/40 pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring transition-all"
            />
          </div>
        </header>

        {filteredPlanets.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredPlanets.map((planet) => {
              const style = getTypeClasses(planet.type);
              return (
                <article
                  key={planet.name}
                  className="rounded-xl border border-border bg-card p-6 shadow-sm hover:border-blue-500/40 hover:shadow-md transition-all duration-300 flex flex-col"
                >
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-2.5 rounded-lg ${style.badge}`}>
                        <Globe2 className="h-6 w-6" />
                      </div>
                      <div>
                        <h2 className="font-semibold text-xl text-foreground">{planet.name}</h2>
                        <p className="text-xs text-muted-foreground">{planet.type}</p>
                      </div>
                    </div>
                  </div>

                  <p className="text-sm text-foreground/80 mb-5 flex-1">{planet.desc}</p>

                  <div className="grid grid-cols-3 gap-4 border-t border-border pt-4 mb-4">
                    <div>
                      <p className="text-xs text-muted-foreground">Mass (M⊕)</p>
                      <p className="font-medium text-sm text-foreground mt-1">{planet.mass}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Radius (R⊕)</p>
                      <p className="font-medium text-sm text-foreground mt-1">{planet.radius}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Distance (AU)</p>
                      <p className="font-medium text-sm text-foreground mt-1">{planet.dist}</p>
                    </div>
                  </div>

                  {planet.moons > 0 && (
                    <div className="mb-4 p-3 bg-muted/40 rounded-lg border border-border">
                      <div className="flex items-center gap-2 mb-1">
                        <Moon className="h-4 w-4 text-purple-500" />
                        <span className="text-xs font-semibold">{planet.moons} Moons</span>
                      </div>
                      <p className="text-xs text-muted-foreground truncate">{planet.moonDetails}</p>
                    </div>
                  )}

                  <button
                    type="button"
                    onClick={() => setSelectedPlanet(planet)}
                    className="w-full h-10 text-sm bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg flex items-center justify-center gap-2 transition-colors"
                  >
                    <Sparkles className="h-4 w-4" /> Discover
                  </button>
                </article>
              );
            })}
          </div>
        ) : (
          <div className="rounded-xl border border-border bg-card p-12 text-center text-muted-foreground">
            No Solar System bodies match &ldquo;{searchTerm}&rdquo;.
          </div>
        )}
      </div>

      {selectedPlanet && (() => {
        const modalStyle = getTypeClasses(selectedPlanet.type);
        return (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm animate-in fade-in"
            role="dialog"
            aria-modal="true"
            aria-labelledby="planet-modal-title"
            onClick={() => setSelectedPlanet(null)}
          >
            <div
              className="bg-card border border-border rounded-2xl w-full max-w-2xl overflow-hidden shadow-2xl relative animate-in zoom-in-95 max-h-[90vh] flex flex-col"
              onClick={(e) => e.stopPropagation()}
            >
              <button
                type="button"
                aria-label="Close planet details"
                onClick={() => setSelectedPlanet(null)}
                className="absolute top-4 right-4 p-2 rounded-full hover:bg-accent transition-colors z-10"
              >
                <X className="h-5 w-5" />
              </button>

              <div className="p-8 pb-6 flex flex-col items-center justify-center relative overflow-hidden bg-gradient-to-b from-blue-500/15 to-card border-b border-border shrink-0">
                <div className="absolute inset-0 flex items-center justify-center opacity-20 pointer-events-none">
                  <Orbit className="h-64 w-64 animate-spin-slow text-blue-500" />
                </div>
                <div className="relative z-10 p-1 rounded-full bg-card border-4 border-border shadow-xl overflow-hidden h-28 w-28 flex items-center justify-center">
                  {planetImageUrl ? (
                    <ImageFallback
                      src={planetImageUrl}
                      alt={selectedPlanet.name}
                      className="h-full w-full object-cover rounded-full"
                    />
                  ) : (
                    <Globe2 className={`h-16 w-16 ${modalStyle.icon}`} />
                  )}
                </div>
                <h2 id="planet-modal-title" className="mt-4 text-3xl font-bold z-10">
                  {selectedPlanet.name}
                </h2>
                <p className="text-xs text-blue-600 dark:text-blue-400 font-semibold tracking-widest uppercase z-10 mt-1">
                  {selectedPlanet.type}
                </p>
              </div>

              <div className="p-6 sm:p-8 space-y-6 overflow-y-auto">
                <p className="text-sm text-foreground/85">{selectedPlanet.desc}</p>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-5">
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Temperature</p>
                    <p className="font-semibold mt-0.5">{selectedPlanet.temp}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Surface Gravity</p>
                    <p className="font-semibold mt-0.5">{selectedPlanet.gravity}</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Distance</p>
                    <p className="font-semibold mt-0.5">{selectedPlanet.dist} AU</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Mass</p>
                    <p className="font-semibold mt-0.5">{selectedPlanet.mass} M⊕</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Radius</p>
                    <p className="font-semibold mt-0.5">{selectedPlanet.radius} R⊕</p>
                  </div>
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Density</p>
                    <p className="font-semibold mt-0.5">
                      {selectedPlanet.densityGCm3 !== undefined
                        ? `${formatNum(selectedPlanet.densityGCm3, 2)} g/cm³`
                        : '-'}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-border">
                  <div>
                    <p className="text-xs text-muted-foreground uppercase">Atmosphere</p>
                    <p className="text-sm font-medium mt-1">{selectedPlanet.atmosphere}</p>
                  </div>
                  {selectedPlanet.moons > 0 && (
                    <div>
                      <p className="text-xs text-muted-foreground uppercase">
                        Major Moons ({selectedPlanet.moons} total)
                      </p>
                      <p className="text-sm font-medium mt-1">{selectedPlanet.moonDetails}</p>
                    </div>
                  )}
                </div>

                {ephemerisExcerpt && (
                  <div className="pt-4 border-t border-border">
                    <p className="text-xs text-muted-foreground uppercase mb-2">
                      NASA JPL Horizons Heliocentric Vector (Live)
                    </p>
                    <pre className="text-[11px] bg-muted/50 border border-border rounded-lg p-3 overflow-x-auto text-foreground/85 whitespace-pre-wrap">
                      {ephemerisExcerpt}
                    </pre>
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })()}
    </div>
  );
};

export default SolarSystem;
