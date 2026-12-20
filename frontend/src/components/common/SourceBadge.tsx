interface SourceBadgeProps {
  status: string;
  label?: string;
}

const STYLES: Record<string, string> = {
  fresh: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25',
  approved: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25',
  validated: 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25',
  cached: 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25',
  derived: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/25',
  research: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  stale: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  artist_concept: 'bg-violet-500/10 text-violet-700 dark:text-violet-300 border-violet-500/25',
  unavailable: 'bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/25',
};

const SourceBadge = ({ status, label }: SourceBadgeProps) => {
  const key = status.toLowerCase();
  const cls = STYLES[key] || 'bg-muted/60 text-muted-foreground border-border';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border capitalize ${cls}`}>
      {label || status.replace(/_/g, ' ')}
    </span>
  );
};

export default SourceBadge;
