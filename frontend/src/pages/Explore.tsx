import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  Sparkles,
} from 'lucide-react';
import { ApiError, apiFetch } from '../lib/api';
import { fetchPlanetsFromSupabase } from '../lib/supabaseFallback';
import { formatNum, toFiniteNumber } from '../lib/format';
import SourceBadge from '../components/common/SourceBadge';
import type { PlanetRecord, PlanetsResponse } from '../types/api';

type SortKey = 'pl_name' | 'pl_rade' | 'pl_masse' | 'pl_orbper';
const PAGE_SIZE = 25;

const Explore = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialQuery = searchParams.get('query') || '';

  const [searchTerm, setSearchTerm] = useState(initialQuery);
  const [debouncedQuery, setDebouncedQuery] = useState(initialQuery);
  const [planets, setPlanets] = useState<PlanetRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState('');

  // Client-side refinements for loaded page
  const [minMass, setMinMass] = useState('');
  const [maxMass, setMaxMass] = useState('');
  const [minRadius, setMinRadius] = useState('');
  const [sortKey, setSortKey] = useState<SortKey>('pl_name');
  const [sortAsc, setSortAsc] = useState(true);

  useEffect(() => {
    const paramQ = searchParams.get('query') || '';
    if (paramQ !== searchTerm) {
      setSearchTerm(paramQ);
      setDebouncedQuery(paramQ);
      setPage(0);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedQuery(searchTerm.trim());
      setPage(0);
    }, 300);
    return () => clearTimeout(t);
  }, [searchTerm]);

  const fetchPlanets = useCallback((signal?: AbortSignal) => {
    setIsLoading(true);
    setError('');
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(page * PAGE_SIZE),
    });
    if (debouncedQuery) params.set('query', debouncedQuery);

    apiFetch<PlanetsResponse>(`/api/planets?${params.toString()}`, { signal })
      .then((data) => {
        setPlanets(data.data || []);
        setTotal(data.total ?? (data.data?.length || 0));
      })
      .catch(async (err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        const sb = await fetchPlanetsFromSupabase(debouncedQuery, PAGE_SIZE, page * PAGE_SIZE);
        if (sb && sb.data.length > 0) {
          setPlanets(sb.data);
          setTotal(sb.total);
          setError('');
        } else {
          setError(
            sb
              ? 'No planets found in Supabase yet. Run scripts/migrate_to_supabase.py or start the backend (./start_dev.ps1).'
              : err instanceof Error
                ? err.message
                : 'Failed to load exoplanet catalog.'
          );
          setPlanets([]);
        }
      })
      .finally(() => setIsLoading(false));
  }, [debouncedQuery, page]);

  useEffect(() => {
    const controller = new AbortController();
    fetchPlanets(controller.signal);
    return () => controller.abort();
  }, [fetchPlanets]);

  const filteredPlanets = useMemo(() => {
    const minM = toFiniteNumber(minMass);
    const maxM = toFiniteNumber(maxMass);
    const minR = toFiniteNumber(minRadius);

    const list = planets.filter((planet) => {
      const mass = toFiniteNumber(planet.pl_masse);
      const rad = toFiniteNumber(planet.pl_rade);
      if (minM !== null && (mass === null || mass < minM)) return false;
      if (maxM !== null && (mass === null || mass > maxM)) return false;
      if (minR !== null && (rad === null || rad < minR)) return false;
      return true;
    });

    return [...list].sort((a, b) => {
      if (sortKey === 'pl_name') {
        return sortAsc
          ? (a.pl_name || '').localeCompare(b.pl_name || '')
          : (b.pl_name || '').localeCompare(a.pl_name || '');
      }
      const av = toFiniteNumber(a[sortKey]);
      const bv = toFiniteNumber(b[sortKey]);
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      return sortAsc ? av - bv : bv - av;
    });
  }, [planets, minMass, maxMass, minRadius, sortKey, sortAsc]);

  const handleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortAsc((v) => !v);
    } else {
      setSortKey(key);
      setSortAsc(key === 'pl_name');
    }
  };

  const resetFilters = () => {
    setSearchTerm('');
    setDebouncedQuery('');
    setMinMass('');
    setMaxMass('');
    setMinRadius('');
    setPage(0);
    setSearchParams({});
  };

  const handleSyncCatalog = async () => {
    setSyncing(true);
    setSyncMessage('');
    try {
      const res = await apiFetch<{ synced: number }>('/api/space/catalog/sync?limit=250', {
        method: 'POST',
      });
      setSyncMessage(`Synced ${res.synced} enriched planets from NASA Exoplanet Archive (pscomppars).`);
      fetchPlanets();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setSyncMessage('Sign in as a researcher or admin to trigger a live NASA TAP catalog sync.');
      } else {
        setSyncMessage(err instanceof Error ? err.message : 'Unable to sync NASA catalog.');
      }
    } finally {
      setSyncing(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="flex-1 p-4 md:p-8 overflow-auto">
      <div className="max-w-7xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4">
        <header className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Explore Exoplanets</h1>
            <p className="text-muted-foreground mt-1">
              Search {total.toLocaleString()} exoplanets with ESI and HZ scores.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <SourceBadge status="cached" label="Local PSCompPars DB" />
            <span className="text-xs text-muted-foreground hidden sm:inline">
              Page {page + 1} of {totalPages}
            </span>
            <button
              type="button"
              disabled={syncing}
              onClick={handleSyncCatalog}
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white px-3.5 py-2 text-xs font-medium disabled:opacity-50 transition-colors"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
              {syncing ? 'Syncing…' : 'Sync NASA pscomppars'}
            </button>
          </div>
        </header>

        {syncMessage && (
          <div className="rounded-lg border border-blue-500/25 bg-blue-500/10 px-4 py-2.5 text-xs text-blue-700 dark:text-blue-300">
            {syncMessage}
          </div>
        )}

        <div className="bg-card border border-border rounded-xl p-4 sm:p-6 shadow-sm flex flex-col md:flex-row gap-3">
          <div className="flex-1 relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <input
              type="search"
              aria-label="Search planet name"
              placeholder="Search planet name (e.g. Kepler, TRAPPIST, 55 Cnc)..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full h-9 rounded-lg border border-border bg-muted/40 pl-9 pr-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            <input
              type="number"
              min="0"
              step="any"
              aria-label="Minimum mass in Earth masses"
              placeholder="Min Mass (M⊕)"
              value={minMass}
              onChange={(e) => setMinMass(e.target.value)}
              className="w-32 h-9 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
            <input
              type="number"
              min="0"
              step="any"
              aria-label="Maximum mass in Earth masses"
              placeholder="Max Mass (M⊕)"
              value={maxMass}
              onChange={(e) => setMaxMass(e.target.value)}
              className="w-32 h-9 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
            <input
              type="number"
              min="0"
              step="any"
              aria-label="Minimum radius in Earth radii"
              placeholder="Min Rad (R⊕)"
              value={minRadius}
              onChange={(e) => setMinRadius(e.target.value)}
              className="w-32 h-9 rounded-lg border border-border bg-muted/40 px-3 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
            <button
              type="button"
              onClick={resetFilters}
              className="h-9 px-3 rounded-lg border border-border bg-muted/40 hover:bg-accent text-sm text-foreground inline-flex items-center gap-1.5 transition-colors"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-500/25 bg-red-500/10 p-4 flex items-center justify-between gap-4 text-sm text-red-600 dark:text-red-400"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
            <button
              type="button"
              onClick={() => fetchPlanets()}
              className="px-3 py-1 rounded-md bg-red-500/20 hover:bg-red-500/30 font-medium transition-colors"
            >
              Retry
            </button>
          </div>
        )}

        <div className="rounded-xl border border-border bg-card shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-muted/60 text-muted-foreground text-xs uppercase font-semibold border-b border-border">
                <tr>
                  <th className="px-6 py-3.5">
                    <button
                      type="button"
                      onClick={() => handleSort('pl_name')}
                      className="inline-flex items-center gap-1 hover:text-foreground transition-colors"
                    >
                      Name <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-6 py-3.5">
                    <button
                      type="button"
                      onClick={() => handleSort('pl_rade')}
                      className="inline-flex items-center gap-1 hover:text-foreground transition-colors"
                    >
                      Radius (R⊕) <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-6 py-3.5">
                    <button
                      type="button"
                      onClick={() => handleSort('pl_masse')}
                      className="inline-flex items-center gap-1 hover:text-foreground transition-colors"
                    >
                      Mass (M⊕) <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-6 py-3.5">
                    <button
                      type="button"
                      onClick={() => handleSort('pl_orbper')}
                      className="inline-flex items-center gap-1 hover:text-foreground transition-colors"
                    >
                      Period (d) <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-6 py-3.5">ESI</th>
                  <th className="px-6 py-3.5">HZ Class</th>
                  <th className="px-6 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {isLoading ? (
                  <tr>
                    <td colSpan={7} className="px-6 py-12 text-center text-muted-foreground">
                      <div className="flex flex-col items-center justify-center gap-3">
                        <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
                        <span>Loading exoplanet catalog…</span>
                      </div>
                    </td>
                  </tr>
                ) : filteredPlanets.length > 0 ? (
                  filteredPlanets.map((planet, idx) => (
                    <tr
                      key={planet.db_id ?? `${planet.pl_name}-${idx}`}
                      className="hover:bg-muted/40 transition-colors"
                    >
                      <td className="px-6 py-3.5 font-medium text-foreground">{planet.pl_name}</td>
                      <td className="px-6 py-3.5 text-muted-foreground">{formatNum(planet.pl_rade, 2)}</td>
                      <td className="px-6 py-3.5 text-muted-foreground">{formatNum(planet.pl_masse, 2)}</td>
                      <td className="px-6 py-3.5 text-muted-foreground">{formatNum(planet.pl_orbper, 2)}</td>
                      <td className="px-6 py-3.5 font-semibold text-emerald-600 dark:text-emerald-400">
                        {planet.esi_score != null ? planet.esi_score.toFixed(3) : '-'}
                      </td>
                      <td className="px-6 py-3.5 text-muted-foreground text-xs">
                        {planet.hz_class || 'Unknown'}
                      </td>
                      <td className="px-6 py-3.5 text-right">
                        <Link
                          to={`/analyze?target=${encodeURIComponent(planet.pl_name)}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 dark:text-blue-400 hover:underline"
                        >
                          <Sparkles className="h-3 w-3" />
                          Analyze
                        </Link>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={7} className="px-6 py-12 text-center text-muted-foreground">
                      No exoplanets match the selected filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between px-6 py-3 border-t border-border bg-muted/30">
              <button
                type="button"
                disabled={page === 0 || isLoading}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-border bg-card hover:bg-accent text-sm disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                <ChevronLeft className="h-4 w-4" /> Previous
              </button>
              <span className="text-xs text-muted-foreground">
                Page {page + 1} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page + 1 >= totalPages || isLoading}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md border border-border bg-card hover:bg-accent text-sm disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Next <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default Explore;
