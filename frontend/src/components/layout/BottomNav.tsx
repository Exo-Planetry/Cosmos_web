import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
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
  const { pathname } = useLocation();
  const containerRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Array<HTMLAnchorElement | null>>([]);
  const [indicator, setIndicator] = useState<{ left: number; width: number; ready: boolean }>({
    left: 0,
    width: 0,
    ready: false,
  });

  const activeIndex = ITEMS.findIndex(({ to, end }) =>
    end ? pathname === to : pathname === to || pathname.startsWith(`${to}/`)
  );

  const measureIndicator = useCallback(() => {
    const container = containerRef.current;
    const el = activeIndex >= 0 ? itemRefs.current[activeIndex] : null;
    if (!container || !el) {
      setIndicator((prev) => ({ ...prev, ready: false }));
      return;
    }
    const cRect = container.getBoundingClientRect();
    const eRect = el.getBoundingClientRect();
    setIndicator({
      left: eRect.left - cRect.left,
      width: eRect.width,
      ready: true,
    });
  }, [activeIndex]);

  useLayoutEffect(() => {
    measureIndicator();
    // Re-measure after label grid expansion settles for exact pill alignment
    const t = window.setTimeout(measureIndicator, 160);
    return () => window.clearTimeout(t);
  }, [measureIndicator]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(measureIndicator);
    ro.observe(container);
    itemRefs.current.forEach((el) => {
      if (el) ro.observe(el);
    });
    window.addEventListener('resize', measureIndicator);
    return () => {
      ro.disconnect();
      window.removeEventListener('resize', measureIndicator);
    };
  }, [measureIndicator]);

  return (
    <nav
      aria-label="Mobile navigation"
      className="fixed bottom-[max(1rem,env(safe-area-inset-bottom))] left-1/2 -translate-x-1/2 z-50 md:hidden max-w-[calc(100vw-1.25rem)]"
    >
      <div
        ref={containerRef}
        className="relative flex items-center gap-0.5 rounded-full border border-border/70 bg-card/85 backdrop-blur-2xl p-1.5 shadow-[0_12px_36px_rgba(15,23,42,0.14)] dark:shadow-[0_14px_40px_rgba(0,0,0,0.55)]"
      >
        {/* Sliding active pill */}
        <span
          aria-hidden="true"
          className="bottom-nav-pill pointer-events-none absolute top-1.5 bottom-1.5 left-0 rounded-full bg-primary/12 dark:bg-primary/20 shadow-[inset_0_1px_0_rgba(255,255,255,0.25)]"
          style={{
            transform: `translate3d(${indicator.left}px, 0, 0)`,
            width: `${indicator.width}px`,
            opacity: indicator.ready ? 1 : 0,
          }}
        />

        {ITEMS.map(({ to, label, icon: Icon, end }, idx) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-label={label}
            ref={(node) => {
              itemRefs.current[idx] = node;
            }}
            className={({ isActive }) =>
              `relative z-10 flex items-center justify-center rounded-full px-3 py-2.5 select-none active:scale-90 focus:outline-none focus:ring-2 focus:ring-ring transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                isActive
                  ? 'text-primary font-semibold'
                  : 'text-muted-foreground hover:text-foreground'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={`h-[19px] w-[19px] shrink-0 transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                    isActive ? 'scale-105 stroke-[2.25]' : 'stroke-[1.85]'
                  }`}
                />
                <span
                  className={`grid transition-[grid-template-columns,opacity,margin] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                    isActive
                      ? 'grid-cols-[1fr] opacity-100 ml-1.5'
                      : 'grid-cols-[0fr] opacity-0 ml-0'
                  }`}
                >
                  <span className="overflow-hidden text-[13px] leading-none whitespace-nowrap">
                    {label}
                  </span>
                </span>
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
};

export default BottomNav;
