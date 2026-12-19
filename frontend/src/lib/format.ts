export function toFiniteNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') {
    return null;
  }
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

export function formatNum(value: unknown, decimals = 2, fallback = 'N/A'): string {
  const num = toFiniteNumber(value);
  if (num === null) return fallback;
  return num.toFixed(decimals);
}

export function parseOptionalNum(raw: string): number | undefined {
  const trimmed = raw.trim();
  if (trimmed === '') return undefined;
  const num = Number(trimmed);
  return Number.isFinite(num) ? num : undefined;
}
