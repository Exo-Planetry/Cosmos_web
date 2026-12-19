import React from 'react';
import type { PipelineProperties } from '../../types/api';
import { formatNum, toFiniteNumber } from '../../lib/format';

interface Props {
  properties: PipelineProperties | null;
  densityGCm3?: number | null;
}

const PropertyEstimator: React.FC<Props> = ({ properties, densityGCm3 }) => {
  if (!properties) return null;

  const hasCgsDensity = toFiniteNumber(densityGCm3) !== null;
  const displayDensity = hasCgsDensity ? densityGCm3 : properties.density;
  const densityUnit = hasCgsDensity ? 'g/cm³' : 'ρ⊕';

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
      <div className="p-4 rounded-xl bg-blue-500/10 border border-blue-500/20">
        <p className="text-xs font-medium text-blue-600 dark:text-blue-400 mb-1">Planet Radius</p>
        <p className="text-xl font-bold text-foreground">
          {toFiniteNumber(properties.radius_earth) !== null
            ? `${formatNum(properties.radius_earth, 2)} R⊕`
            : 'N/A'}
        </p>
      </div>
      <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
        <p className="text-xs font-medium text-emerald-600 dark:text-emerald-400 mb-1">Planet Mass</p>
        <p className="text-xl font-bold text-foreground">
          {toFiniteNumber(properties.mass_earth) !== null
            ? `${formatNum(properties.mass_earth, 2)} M⊕`
            : 'N/A'}
        </p>
      </div>
      <div className="p-4 rounded-xl bg-purple-500/10 border border-purple-500/20">
        <p className="text-xs font-medium text-purple-600 dark:text-purple-400 mb-1">Density</p>
        <p className="text-xl font-bold text-foreground">
          {toFiniteNumber(displayDensity) !== null
            ? `${formatNum(displayDensity, 2)} ${densityUnit}`
            : 'N/A'}
        </p>
      </div>
      <div className="p-4 rounded-xl bg-orange-500/10 border border-orange-500/20">
        <p className="text-xs font-medium text-orange-600 dark:text-orange-400 mb-1">Eq. Temperature</p>
        <p className="text-xl font-bold text-foreground">
          {toFiniteNumber(properties.equilibrium_temperature_k) !== null
            ? `${formatNum(properties.equilibrium_temperature_k, 1)} K`
            : 'N/A'}
        </p>
      </div>
    </div>
  );
};

export default PropertyEstimator;
