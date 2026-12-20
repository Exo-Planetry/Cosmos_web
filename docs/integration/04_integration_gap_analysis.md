# 04 — Integration Gap Analysis

| Severity | Area | Gap Identified | Resolution |
|---|---|---|---|
| High | `Dashboard.tsx` | Hardcoded `DISCOVERY_TIMELINE` array (`2010: 500 ... 2026: 6000`) used as initial/fallback state | Replaced with live `/api/v1/analytics/discoveries`, `/api/v1/analytics/completeness`, and `SourceBadge` freshness label |
| High | `Explore.tsx` | Clicking `Sync NASA pscomppars` while signed out returned a generic 401 error after RBAC hardening | Added explicit auth guidance message for HTTP 401 and `SourceBadge` (`Local PSCompPars DB`) |
| Medium | `AIAssistant.tsx` | No visibility into actual ML model registry or research-only vs. validated status | Added `Models` tab backed by `/api/v1/ml/models` showing honest approval statuses, real ROC-AUC/PR-AUC/F1 metrics, and limitations |
| Medium | `Stars.tsx` | Hydrated from legacy `/api/solar-system/planets` (only 8 planets, limited physics) | Switched to `/api/v1/solar-system/bodies` (25 bodies including moons, sidereal vs. solar day, snapshot date, densities, escape velocities) |
| Medium | `api.ts` | No default request timeout on `fetch()` calls | Added 20s configurable `timeoutMs` composing cleanly with caller `AbortSignal` |
| Medium | `SpaceHub.tsx` / `Dashboard.tsx` | External NASA/APOD `<img>` tags had no graceful error fallback | Created reusable `ImageFallback` component with lazy loading and accessible fallback state |
| Medium | `app/main.py` | No separate `/health/live` and `/health/ready` probes for deployment orchestration | Added `/health/live` and DB-backed `/health/ready` (`SELECT 1`, returns 503 when DB unreachable) |
| Low | `Layout.tsx` | No keyboard "Skip to main content" link | Added accessible skip link targeting `#main-content` |
