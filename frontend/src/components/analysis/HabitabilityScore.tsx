import React from 'react';
import { Activity, ShieldCheck, ShieldAlert, Droplets, Thermometer, Wind } from 'lucide-react';
import type { HabitabilityData } from '../../types/api';
import { formatNum, toFiniteNumber } from '../../lib/format';

interface Props {
  habitability: HabitabilityData | null;
}

const HabitabilityScore: React.FC<Props> = ({ habitability }) => {
  if (!habitability) return null;

  const statusLower = (habitability.status || '').toLowerCase();
  const isNegated =
    statusLower.includes('not habitable') ||
    statusLower.includes('non-habitable') ||
    statusLower.includes('unlikely') ||
    statusLower.includes('unfavorable') ||
    statusLower.includes('non-rocky');
  const isHabitable =
    !isNegated &&
    (statusLower.includes('potentially habitable') ||
      statusLower === 'habitable' ||
      Boolean(habitability.in_conservative_hz && habitability.surface_liquid_water_potential));

  const rawScore = toFiniteNumber(habitability.score) ?? 0;
  const scorePct = Math.max(0, Math.min(100, rawScore * 100));

  const colorClass = isHabitable
    ? 'text-emerald-600 dark:text-emerald-400'
    : 'text-amber-600 dark:text-amber-400';
  const bgClass = isHabitable
    ? 'bg-emerald-500/10 border-emerald-500/25'
    : 'bg-amber-500/10 border-amber-500/25';

  return (
    <div className="mt-6 space-y-4">
      <div className={`p-6 rounded-xl border flex flex-col md:flex-row items-center gap-6 ${bgClass}`}>
        <div className={`p-4 rounded-full bg-background/70 border border-border ${colorClass}`}>
          <Activity className="h-8 w-8" />
        </div>
        <div className="flex-1 text-center md:text-left">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-1">
            Physical Habitability Assessment
          </h3>
          <p className={`text-2xl font-bold ${colorClass}`}>{habitability.status}</p>
          <p className="text-sm mt-2 text-foreground/80">
            Composite Index Score: <strong>{scorePct.toFixed(1)}%</strong>
          </p>
        </div>
        <div
          className="w-full md:w-48 h-2.5 bg-muted rounded-full overflow-hidden border border-border"
          role="progressbar"
          aria-valuenow={Math.round(scorePct)}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Habitability composite score"
        >
          <div
            className={`h-full transition-[width] duration-500 ease-out ${
              isHabitable ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
            style={{ width: `${scorePct}%` }}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 bg-muted/40 border border-border rounded-lg flex items-start gap-3">
          <Thermometer className="h-5 w-5 text-blue-500 mt-0.5 shrink-0" />
          <div>
            <p className="text-xs text-muted-foreground uppercase">Stellar Flux</p>
            <p className="text-sm font-medium mt-1">
              {toFiniteNumber(habitability.stellar_flux_earth) !== null
                ? `${formatNum(habitability.stellar_flux_earth, 2)} S⊕`
                : 'N/A'}
            </p>
          </div>
        </div>

        <div className="p-4 bg-muted/40 border border-border rounded-lg flex items-start gap-3">
          {habitability.in_optimistic_hz ? (
            <ShieldCheck className="h-5 w-5 text-emerald-500 mt-0.5 shrink-0" />
          ) : (
            <ShieldAlert className="h-5 w-5 text-red-500 mt-0.5 shrink-0" />
          )}
          <div>
            <p className="text-xs text-muted-foreground uppercase">Habitable Zone</p>
            <p className="text-sm font-medium mt-1">
              {habitability.in_conservative_hz
                ? 'Conservative HZ'
                : habitability.in_optimistic_hz
                  ? 'Optimistic HZ'
                  : 'Outside HZ'}
            </p>
          </div>
        </div>

        <div className="p-4 bg-muted/40 border border-border rounded-lg flex items-start gap-3">
          <Wind className="h-5 w-5 text-purple-500 mt-0.5 shrink-0" />
          <div>
            <p className="text-xs text-muted-foreground uppercase">Atmos. Retention</p>
            <p className="text-sm font-medium mt-1">
              {habitability.retains_water_atmosphere ? 'Retains Volatiles (Jeans)' : 'Subject to escape'}
            </p>
          </div>
        </div>

        <div className="p-4 bg-muted/40 border border-border rounded-lg flex items-start gap-3">
          <Droplets className="h-5 w-5 text-blue-500 mt-0.5 shrink-0" />
          <div>
            <p className="text-xs text-muted-foreground uppercase">Surface Conditions</p>
            <p className="text-sm font-medium mt-1">
              {habitability.surface_liquid_water_potential
                ? 'Liquid Water Possible'
                : 'Unfavorable'}
            </p>
            {habitability.is_tidally_locked && (
              <p className="text-xs text-amber-600 dark:text-amber-400 mt-0.5">
                Likely Tidally Locked
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default HabitabilityScore;
