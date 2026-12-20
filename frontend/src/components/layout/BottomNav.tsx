import { NavLink } from 'react-router-dom';
import {
  Database,
  Home,
  MessageSquare,
  Telescope,
  TrendingUp,
  User,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';

interface BottomNavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

const ITEMS: BottomNavItem[] = [
  { to: '/', label: 'Home', icon: Home, end: true },
  { to: '/explore', label: 'Explore', icon: TrendingUp },
  { to: '/archive', label: 'Archive', icon: Database },
  { to: '/discover', label: 'Lab', icon: Telescope },
  { to: '/ai', label: 'AI', icon: MessageSquare },
  { to: '/auth', label: 'Account', icon: User },
];

const BottomNav = () => {
  return (
    <nav
      aria-label="Mobile navigation"
      className="fixed bottom-4 left-1/2 -translate-x-1/2 z-50 lg:hidden max-w-[calc(100vw-1.5rem)]"
    >
      <div className="flex items-center gap-1 rounded-full border border-border bg-card/95 backdrop-blur-xl px-2 py-1.5 shadow-[0_10px_30px_rgba(15,23,42,0.12)] dark:shadow-[0_10px_30px_rgba(0,0,0,0.5)]">
        {ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-label={label}
            className={({ isActive }) =>
              `group relative flex items-center justify-center rounded-full transition-all duration-200 ease-out focus:outline-none focus:ring-2 focus:ring-ring ${
                isActive
                  ? 'bg-muted text-foreground px-3.5 py-2 gap-2 shadow-inner'
                  : 'text-muted-foreground hover:text-foreground hover:bg-muted/50 p-2.5'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={`h-[18px] w-[18px] shrink-0 transition-transform duration-200 ${
                    isActive ? 'scale-105 stroke-[2.25]' : 'group-hover:scale-105 stroke-[1.9]'
                  }`}
                />
                {isActive && (
                  <span className="text-[13px] font-semibold leading-none whitespace-nowrap animate-in fade-in">
                    {label}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
};

export default BottomNav;
