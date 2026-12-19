# COSMOS v5.1 — Exoplanet Discovery & Space Research Platform

Full-stack scientific exoplanet exploration, analysis, and live space telemetry platform powered by **FastAPI**, **SQLAlchemy / Alembic**, **React + Vite + Tailwind v4**, and free public **NASA / JPL / SIMBAD / Open Notify** APIs (no API keys required).

## Key Features
- **NASA Exoplanet Archive Explorer (`/archive`)** — Direct integration with official IPAC/Caltech TAP tables: `pscomppars` (live counts, method & year charts), `cumulative` (Kepler KOIs), `stellarhosts` (multi-planet host stars), `ps` (published literature comparisons), `transitspec`, **Transit Ephemeris Predictor** (upcoming ingress/mid-transit/egress in UTC), and cleaned **Direct Imaging & Microlensing** reference snapshots.
- **Discovery & Habitability Lab (`/discover`)** — Analytical quadratic limb-darkening **Transit Light-Curve Simulator**, exact **Kopparapu et al. (2013/2014)** Habitable Zone calculator, **Earth Similarity Index (ESI)** rankings, and **NASA TESS TOI** sync table.
- **Live Space Hub (`/space`)** — NASA APOD, searchable **NASA Image Library** with lightbox, live ISS position, JPL Near-Earth Object Close Approaches (`cad.api`), JPL Fireballs (`fireball.api`), and NASA EONET v3 natural events.
- **Explore Exoplanets (`/explore`)** — Server-side paginated catalog search, sorting, ESI & HZ badges, and live **Sync NASA `pscomppars`**.
- **Solar System (`/stars`)** — Local planetary reference enriched with derived physics, live NASA imagery, and JPL Horizons ephemeris excerpts.
- **Analysis Pipeline (`/analyze`)** — Multi-method physics pipeline (Transit, RV, Direct Imaging, Astrometry, Microlensing, Phase Curve, Spectroscopy), CSV/FITS light-curve upload, anomaly screening, habitability assessment, and HTML/CSV/PDF report exports.
- **Catalog Assistant (`/ai`)** — Live NASA Exoplanet Archive target lookup assistant.
- **Authentication & Security** — Scrypt password hashing, hardened JWT verification, server-enforced roles, rate limiting, and ownership-scoped analysis endpoints.

## Local Development

### Backend
```bash
pip install -r requirements.txt
# Optional heavy ML dependencies (PyTorch, SHAP, Transformers):
# pip install -r requirements-ml.txt

alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Or run `python app.py` (uses `PORT` and `DEBUG` env vars).

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Configure `VITE_API_URL` in production builds when the frontend (Vercel) is deployed separately from the FastAPI backend (Render).

## Verification
```bash
python -m pytest tests.py -v
cd frontend && npm run build && npx tsc --noEmit && npm run lint
```

## Scientific Disclaimer
Habitability scores, Earth Similarity Index (ESI), Kopparapu habitable-zone boundaries, and transit simulations are scientific estimates and educational/research baselines — not confirmed detections of exoplanets or evidence of extraterrestrial life.
