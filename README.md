# Weather-Aware Truck Routing

A full-stack React + Django web application that helps truck drivers choose the safest route based on weather forecasts, load weight, and travel time.

## Live Deployment
- **Frontend (Vercel):** https://frontend-ritesh-21s.vercel.app/
- **Backend Healthcheck (Render):** https://bestroutefinder.onrender.com/api/health

## Screenshots
![Seattle to Spokane Route Comparison](docs/screenshots/best-route-between-Seattle,%20WA-and-Spokane,%20WA.png)

## Architecture

```
+-----------------------+        HTTPS / JSON        +---------------------------+
|  React + Vite         | -------------------------> |  Django + DRF             |
|  react-map-gl         |  POST /api/plan            |  - routing.py (Mapbox)    |
|  - RouteForm          |  POST /api/heatmap         |  - checkpoints.py         |
|  - RouteCard          |  GET  /api/geocode         |  - weather.py (Open-Meteo)|
|  - RouteMap + Heatmap |                            |  - risk.py / recommend.py |
+-----------------------+                            +---------------------------+
```

## Setup

### Backend
1. `cd backend`
2. `python -m venv .venv` and activate it
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set `MAPBOX_ACCESS_TOKEN`
5. `python manage.py runserver` (runs on `http://127.0.0.1:8000`)

### Frontend
1. `cd frontend`
2. `npm install`
3. Copy `.env.example` to `.env` and set `VITE_MAPBOX_ACCESS_TOKEN`
4. `npm run dev` (runs on `http://localhost:5173`)

## Running Tests
- Backend: `cd backend && .\.venv\Scripts\pytest.exe --ds=config.settings -v`
- Frontend: `cd frontend && npm test`

## API Endpoints
- `GET /api/health` — Healthcheck (`{"status": "ok"}`)
- `GET /api/geocode?q=...` — Proxies Mapbox Geocoding API
- `POST /api/plan` — Accepts `{origin, destination, departure_time, load_weight_lb, interval_miles}`; returns 3 routes, checkpoints, risk breakdown, `recommended_route_id`, `recommendation_reason`, and `no_safe_route`
- `POST /api/heatmap` — Accepts `{route_geometries, departure_time, load_weight_lb}`; returns GeoJSON points with `h0..h47` normalized risk weights

## Risk Rules & Boundary Handling

| Level | Score | Wind (mph) | Rain (in/hr) | Snow (in/hr) |
| --- | --- | --- | --- | --- |
| Low | 0 | `< 25` | `< 0.10` | `< 0.5` |
| Moderate | 1 | `25 – <35` | `0.10 – 0.25` | `0.5 – 1.0` |
| High | 2 | `35 – <45` | `> 0.25 – 0.50` | `> 1.0 – 2.0` |
| Severe | 3 | `45 – <55` | `> 0.50 – 1.00` | `> 2.0 – 3.0` |
| No Travel | 4 | `>= 55` | `> 1.00` | `> 3.0` |

**Load-Weight Escalation Rules:**
- Wind `>= 55 mph` -> **No Travel** for any load
- Wind `45–54 mph` (`45 <= wind < 55`) AND `load > 30,000 lb` -> **No Travel**
- Wind `35–44 mph` (`35 <= wind < 45`) AND `load > 40,000 lb` -> **Severe** (`max(base, Severe)`)

## Ranking Logic
Routes are ranked ascending by:
`(has_no_travel, severe_miles, high_miles, avg_risk, duration_minutes)`
Routes with any No Travel checkpoint are excluded from recommendation unless all routes have No Travel, in which case `no_safe_route=true` and the least severe route is recommended with a warning.

## Assumptions & Limitations
- Forecast hour nearest to each checkpoint's ETA is used; ETAs beyond the 72-hour Open-Meteo horizon are clamped to the last available hour and flagged `forecast_clamped=true`.
- Sustained 10m wind speed (`wind_speed_10m`) is used.
- Each checkpoint covers the route miles up to the next checkpoint.
- If Mapbox returns fewer than 3 distinct alternatives, perpendicular offset via-waypoints near the midpoint are queried; if fewer than 3 truly distinct routes exist, `route_note` explains this.

## Deployment
- **Backend (Render):** Connect repo using `render.yaml` (`rootDir: backend`), set `MAPBOX_ACCESS_TOKEN` and `CORS_ALLOWED_ORIGINS` in Render dashboard.
- **Frontend (Vercel):** Import `frontend/` directory (`vercel.json` included), set `VITE_MAPBOX_ACCESS_TOKEN` and `VITE_API_BASE_URL` pointing to your Render URL.
