import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  SunMedium,
  Telescope,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ApiError, apiFetch } from '../lib/api';
import { formatNum } from '../lib/format';
import type {
  HZCalcResponse,
  PlanetRecord,
  TessCandidateRecord,
  TransitSimResponse,
} from '../types/api';

const DISPOSITIONS = ['', 'CP', 'KP', 'PC', 'FP'];

const hzBadgeClass = (hz?: string | null) => {
  const s = (hz || '').toLowerCase();
  if (s.includes('conservative')) return 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-400';
  if (s.includes('optimistic') || s.includes('temperate'))
    return 'bg-blue-500/15 text-blue-600 dark:text-blue-400';
  if (s.includes('hot')) return 'bg-orange-500/15 text-orange-600 dark:text-orange-400';
  if (s.includes('cold')) return 'bg-cyan-500/15 text-cyan-600 dark:text-cyan-400';
  return 'bg-muted text-muted-foreground';
};

const Discover = () => {
  // Interactive Transit Simulator state
  const [rpRs, setRpRs] = useState(0.1);
  const [positionPct, setPositionPct] = useState(50);
  const [impactParam, setImpactParam] = useState(0.2);
  const [transitSim, setTransitSim] = useState<TransitSimResponse | null>(null);

  // Kopparapu HZ calculator state
  const [starTeff, setStarTeff] = useState(5778);
  const [starRadius, setStarRadius] = useState(1.0);
  const [hz, setHz] = useState<HZCalcResponse | null>(null);

  // Habitable Catalog & TESS TOI state
  const [habitable, setHabitable] = useState<PlanetRecord[]>([]);
  const [habSource, setHabSource] = useState('');
  const [loadingHab, setLoadingHab] = useState(true);

  const [tess, setTess] = useState<TessCandidateRecord[]>([]);
  const [tessTotal, setTessTotal] = useState(0);
  const [disposition, setDisposition] = useState('');
  const [syncingTess, setSyncingTess] = useState(false);
  const [tessMessage, setTessMessage] = useState('');

  // Transit sim update
  useEffect(() => {
    const controller = new AbortController();
    const t = setTimeout(() => {
      apiFetch<TransitSimResponse>('/api/space/transit-simulate', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({
          rp_rs: rpRs,
          impact_param: impactParam,
          planet_position_pct: positionPct,
          u1: 0.3,
          u2: 0.2,
        }),
      })
        .then((res) => setTransitSim(res))
        .catch(() => {});
    }, 80);
    return () => {
      clearTimeout(t);
      controller.abort();
    };
  }, [rpRs, impactParam, positionPct]);

  // Kopparapu HZ update
  useEffect(() => {
    const controller = new AbortController();
    const t = setTimeout(() => {
      apiFetch<HZCalcResponse>('/api/space/hz-calculator', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({
          stellar_teff_k: starTeff,
          stellar_radius_solar: starRadius,
        }),
      })
        .then((res) => setHz(res))
        .catch(() => {});
    }, 80);
    return () => {
      clearTimeout(t);
      controller.abort();
    };
  }, [starTeff, starRadius]);

  const loadTess = useCallback((disp: string, signal?: AbortSignal) => {
    const q = disp ? `?disposition=${encodeURIComponent(disp)}&limit=25` : '?limit=25';
    apiFetch<{ data: TessCandidateRecord[]; total: number }>(`/api/space/tess${q}`, { signal })
      .then((res) => {
        setTess(res.data || []);
        setTessTotal(res.total || 0);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    apiFetch<{ source?: string; data: PlanetRecord[] }>('/api/space/habitable-catalog?limit=15', {
      signal: controller.signal,
    })
      .then((res) => {
        setHabitable(res.data || []);
        setHabSource(res.source || '');
      })
      .catch(() => {})
      .finally(() => setLoadingHab(false));
    loadTess(disposition, controller.signal);
    return () => controller.abort();
  }, [disposition, loadTess]);

  const handleSyncTess = async () => {
    setSyncingTess(true);
    setTessMessage('');
    try {
      const res = await apiFetch<{ synced: number }>('/api/space/tess/sync?limit=150', {
        method: 'POST',
      });
      setTessMessage(`Synced ${res.synced} live TESS TOI candidates from NASA.`);
      loadTess(disposition);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setTessMessage('Sign in as a researcher or admin to trigger a live NASA TESS TOI sync.');
      } else {
        setTessMessage(err instanceof Error ? err.message : 'Unable to sync TESS TOI table.');
      }
    } finally {
      setSyncingTess(false);
    }
  };

  // Visual SVG star color based on Teff
  const starColor =
    starTeff < 3700
      ? '#f97316'
      : starTeff < 5200
        ? '#fbbf24'
        : starTeff < 6200
          ? '#fde68a'
          : '#bfdbfe';

  const currentX = transitSim?.current_x_rstar ?? 0;
  const starRadiusPx = 64;
  const planetRadiusPx = Math.max(4, starRadiusPx * rpRs);
  const planetCx = 160 + currentX * starRadiusPx;
  const planetCy = 90 + impactParam * starRadiusPx;

  const hzMaxAu = hz ? Math.max(hz.optimistic_outer_au * 1.15, 0.2) : 2.0;

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-8 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h1 className="text-3xl md:text-4xl font-bold tracking-tight">Discovery &amp; Habitability Lab</h1>
            <p className="text-muted-foreground mt-1">
              Interactive transit physics, Kopparapu (2013/2014) HZ model, live TESS TOI candidates &amp; ESI rankings.
            </p>
          </div>
          <span className="text-xs px-3 py-1 rounded-full bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/25 inline-flex items-center gap-1.5 self-start sm:self-auto">
            <ShieldCheck className="h-3.5 w-3.5" /> Scientific Estimates · Not Life Proof
          </span>
        </header>

        {/* Interactive Simulators Row */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Transit Light-Curve Simulator */}
          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-lg bg-blue-500/15 text-blue-600 dark:text-blue-400">
                  <Activity className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="font-semibold text-lg">Transit Light-Curve Simulator</h2>
                  <p className="text-xs text-muted-foreground">Quadratic limb-darkened eclipse geometry</p>
                </div>
              </div>
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-muted text-foreground">
                Dip: {formatNum(transitSim?.max_depth_percent, 2)}% ({formatNum(transitSim?.max_depth_ppm, 0)} ppm)
              </span>
            </div>

            <div className="rounded-xl bg-slate-950 border border-border overflow-hidden flex items-center justify-center p-2">
              <svg viewBox="0 0 320 180" className="w-full max-w-sm h-40" aria-label="Transit geometry diagram">
                <defs>
                  <radialGradient id="simStarGrad" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="#fff7ed" />
                    <stop offset="70%" stopColor="#fbbf24" />
                    <stop offset="100%" stopColor="#d97706" />
                  </radialGradient>
                </defs>
                <circle cx="160" cy="90" r={starRadiusPx} fill="url(#simStarGrad)" />
                <line x1="12" y1={planetCy} x2="308" y2={planetCy} stroke="#475569" strokeDasharray="4 4" strokeWidth="1" />
                <circle cx={planetCx} cy={planetCy} r={planetRadiusPx} fill="#020617" stroke="#38bdf8" strokeWidth="1.2" />
              </svg>
            </div>

            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={transitSim?.curve || []} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" vertical={false} />
                  <XAxis dataKey="position_pct" stroke="currentColor" opacity={0.5} fontSize={11} tickFormatter={(v) => `${v}%`} />
                  <YAxis domain={['auto', 1.002]} stroke="currentColor" opacity={0.5} fontSize={11} tickFormatter={(v) => Number(v).toFixed(3)} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: 'var(--chart-tooltip-bg)',
                      borderColor: 'var(--chart-tooltip-border)',
                      color: 'var(--chart-tooltip-text)',
                      borderRadius: '8px',
                    }}
                  />
                  <ReferenceLine x={positionPct} stroke="#38bdf8" strokeDasharray="3 3" />
                  <Line type="monotone" dataKey="flux" name="Normalized Flux" stroke="#3b82f6" strokeWidth={2.2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
              <label className="space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Planet position</span>
                  <span className="font-semibold">{positionPct}%</span>
                </div>
                <input type="range" min="0" max="100" step="1" value={positionPct} onChange={(e) => setPositionPct(Number(e.target.value))} className="w-full accent-blue-600" />
              </label>
              <label className="space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Radius ratio (Rp/R*)</span>
                  <span className="font-semibold">{(rpRs * 100).toFixed(1)}%</span>
                </div>
                <input type="range" min="0.02" max="0.25" step="0.005" value={rpRs} onChange={(e) => setRpRs(Number(e.target.value))} className="w-full accent-blue-600" />
              </label>
              <label className="space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Impact param (b)</span>
                  <span className="font-semibold">{impactParam.toFixed(2)}</span>
                </div>
                <input type="range" min="0" max="0.95" step="0.05" value={impactParam} onChange={(e) => setImpactParam(Number(e.target.value))} className="w-full accent-blue-600" />
              </label>
            </div>
          </div>

          {/* Kopparapu Habitable Zone Calculator */}
          <div className="rounded-2xl border border-border bg-card p-6 shadow-sm space-y-5 flex flex-col">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-amber-500/15 text-amber-600 dark:text-amber-400">
                <SunMedium className="h-5 w-5" />
              </div>
              <div>
                <h2 className="font-semibold text-lg">Kopparapu Habitable Zone Model</h2>
                <p className="text-xs text-muted-foreground">Exact polynomial S_eff(T_eff) boundaries in AU</p>
              </div>
            </div>

            <div className="flex-1 flex flex-col justify-center gap-6 py-4">
              <div className="relative h-20 rounded-xl bg-slate-950 border border-border overflow-hidden flex items-center px-4">
                {/* Host Star */}
                <div
                  className="h-12 w-12 rounded-full shrink-0 shadow-lg z-10"
                  style={{ backgroundColor: starColor, boxShadow: `0 0 28px ${starColor}88` }}
                />
                {/* Zones Bar */}
                {hz && (
                  <div className="relative flex-1 h-10 ml-3">
                    <div
                      className="absolute top-0 bottom-0 rounded bg-amber-500/35 border border-amber-400/50"
                      style={{
                        left: `${(hz.optimistic_inner_au / hzMaxAu) * 100}%`,
                        width: `${Math.max(2, ((hz.optimistic_outer_au - hz.optimistic_inner_au) / hzMaxAu) * 100)}%`,
                      }}
                      title="Optimistic HZ (Recent Venus – Early Mars)"
                    />
                    <div
                      className="absolute top-1 bottom-1 rounded bg-emerald-500/65 border border-emerald-300/70"
                      style={{
                        left: `${(hz.conservative_inner_au / hzMaxAu) * 100}%`,
                        width: `${Math.max(2, ((hz.conservative_outer_au - hz.conservative_inner_au) / hzMaxAu) * 100)}%`,
                      }}
                      title="Conservative HZ (Runaway – Maximum Greenhouse)"
                    />
                  </div>
                )}
              </div>

              {hz && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                  <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
                    <p className="text-[11px] text-muted-foreground">Opt. Inner</p>
                    <p className="font-bold text-sm mt-0.5">{formatNum(hz.optimistic_inner_au, 2)} AU</p>
                  </div>
                  <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25">
                    <p className="text-[11px] text-muted-foreground">Cons. Inner</p>
                    <p className="font-bold text-sm mt-0.5">{formatNum(hz.conservative_inner_au, 2)} AU</p>
                  </div>
                  <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25">
                    <p className="text-[11px] text-muted-foreground">Cons. Outer</p>
                    <p className="font-bold text-sm mt-0.5">{formatNum(hz.conservative_outer_au, 2)} AU</p>
                  </div>
                  <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
                    <p className="text-[11px] text-muted-foreground">Opt. Outer</p>
                    <p className="font-bold text-sm mt-0.5">{formatNum(hz.optimistic_outer_au, 2)} AU</p>
                  </div>
                </div>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <label className="space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Host Star Teff</span>
                  <span className="font-semibold">{starTeff} K</span>
                </div>
                <input type="range" min="2600" max="7200" step="50" value={starTeff} onChange={(e) => setStarTeff(Number(e.target.value))} className="w-full accent-amber-500" />
              </label>
              <label className="space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Host Star Radius</span>
                  <span className="font-semibold">{starRadius.toFixed(2)} R⊙</span>
                </div>
                <input type="range" min="0.1" max="2.5" step="0.05" value={starRadius} onChange={(e) => setStarRadius(Number(e.target.value))} className="w-full accent-amber-500" />
              </label>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Luminosity: <strong>{hz ? hz.luminosity_solar.toFixed(3) : '—'} L⊙</strong> ·
              Green = Conservative HZ · Amber = Optimistic HZ
            </p>
          </div>
        </section>

        {/* Ranked Habitable Worlds (ESI) */}
        <section className="rounded-2xl border border-border bg-card overflow-hidden shadow-sm">
          <div className="p-6 border-b border-border flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-xl font-bold">Top Earth-Similarity Candidates (ESI)</h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Source: {habSource || 'Loading…'} · Ranked by weighted geometric-mean ESI
              </p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-muted/60 text-muted-foreground text-xs uppercase font-semibold border-b border-border">
                <tr>
                  <th className="px-6 py-3">Planet</th>
                  <th className="px-6 py-3">ESI</th>
                  <th className="px-6 py-3">HZ Class</th>
                  <th className="px-6 py-3">Radius (R⊕)</th>
                  <th className="px-6 py-3">Flux (S⊕)</th>
                  <th className="px-6 py-3">Eq. Temp (K)</th>
                  <th className="px-6 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {loadingHab ? (
                  <tr>
                    <td colSpan={7} className="px-6 py-10 text-center text-muted-foreground">
                      <Loader2 className="h-5 w-5 animate-spin inline text-blue-500 mr-2" />
                      Computing ESI rankings…
                    </td>
                  </tr>
                ) : (
                  habitable.map((p) => (
                    <tr key={p.pl_name} className="hover:bg-muted/40 transition-colors">
                      <td className="px-6 py-3 font-medium">{p.pl_name}</td>
                      <td className="px-6 py-3 font-bold text-emerald-600 dark:text-emerald-400">
                        {p.esi_score != null ? p.esi_score.toFixed(3) : '—'}
                      </td>
                      <td className="px-6 py-3">
                        <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${hzBadgeClass(p.hz_class)}`}>
                          {p.hz_class || 'Unknown'}
                        </span>
                      </td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(p.pl_rade, 2)}</td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(p.pl_insol, 2)}</td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(p.pl_eqt, 0)}</td>
                      <td className="px-6 py-3 text-right">
                        <Link
                          to={`/analyze?target=${encodeURIComponent(p.pl_name)}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline"
                        >
                          <Sparkles className="h-3 w-3" /> Analyze
                        </Link>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* TESS Objects of Interest (TOI) */}
        <section className="rounded-2xl border border-border bg-card overflow-hidden shadow-sm">
          <div className="p-6 border-b border-border flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-purple-500/15 text-purple-600 dark:text-purple-400">
                <Telescope className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-xl font-bold">NASA TESS Candidates (TOI)</h2>
                <p className="text-xs text-muted-foreground">{tessTotal} candidates cached in database</p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {DISPOSITIONS.map((d) => (
                <button
                  key={d || 'all'}
                  type="button"
                  onClick={() => setDisposition(d)}
                  className={`text-xs px-3 py-1.5 rounded-full border transition-colors ${
                    disposition === d
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'border-border bg-muted/40 text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {d || 'All'}
                </button>
              ))}
              <button
                type="button"
                disabled={syncingTess}
                onClick={handleSyncTess}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium disabled:opacity-50 transition-colors"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${syncingTess ? 'animate-spin' : ''}`} />
                {syncingTess ? 'Syncing…' : 'Sync NASA TESS'}
              </button>
            </div>
          </div>

          {tessMessage && (
            <div className="px-6 py-2.5 bg-blue-500/10 border-b border-border text-xs text-blue-700 dark:text-blue-300">
              {tessMessage}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-muted/60 text-muted-foreground text-xs uppercase font-semibold border-b border-border">
                <tr>
                  <th className="px-6 py-3">TOI</th>
                  <th className="px-6 py-3">Disp.</th>
                  <th className="px-6 py-3">ESI</th>
                  <th className="px-6 py-3">HZ Class</th>
                  <th className="px-6 py-3">Radius (R⊕)</th>
                  <th className="px-6 py-3">Period (d)</th>
                  <th className="px-6 py-3">Depth (ppm)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {tess.length > 0 ? (
                  tess.map((t) => (
                    <tr key={t.toi} className="hover:bg-muted/40 transition-colors">
                      <td className="px-6 py-3 font-medium">TOI-{t.toi}</td>
                      <td className="px-6 py-3 text-xs font-semibold">{t.disposition || '—'}</td>
                      <td className="px-6 py-3 font-semibold text-emerald-600 dark:text-emerald-400">
                        {t.esi_score != null ? t.esi_score.toFixed(3) : '—'}
                      </td>
                      <td className="px-6 py-3">
                        <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${hzBadgeClass(t.hz_class)}`}>
                          {t.hz_class || 'Unknown'}
                        </span>
                      </td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(t.radius_earth, 2)}</td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(t.orbital_period_days, 2)}</td>
                      <td className="px-6 py-3 text-muted-foreground">{formatNum(t.transit_depth_ppm, 0)}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={7} className="px-6 py-10 text-center text-muted-foreground text-sm">
                      No TESS TOI candidates synced yet. Click &ldquo;Sync NASA TESS&rdquo; to pull live candidates from NASA Exoplanet Archive.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
};

export default Discover;
