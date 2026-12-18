# 5–10 Minute Loom Walkthrough Script

1. **Intro (30s):** Introduce Weather-Aware Truck Routing (React + Vite + Mapbox GL JS frontend, Django + DRF backend, Open-Meteo weather).
2. **Live Demo (2–3m):**
   - Enter `Dallas, TX` to `Denver, CO`, `42,000 lb`, `25 miles` interval.
   - Show 3 distinct routes on the map, the thicker Recommended route, and the plain-English recommendation reason.
   - Click a checkpoint circle to show the popup (mile marker, local ETA, wind/rain/snow, risk level, and triggering rule).
3. **Heatmap Slider (1–2m):**
   - Drag the 0–48 hour slider to show instant GPU-driven `heatmap-weight` updates (`["get", "h" + hour]`) with no network refetch.
   - Toggle the heatmap on/off.
4. **Risk Logic & Tests (2m):**
   - Open `backend/routing_app/risk.py` and `recommend.py` to show pure functions and load-weight escalation rules.
   - Run `pytest` (31 tests) and `npm test` (3 tests) to show full boundary coverage.
5. **Code Layout & Deployment (1m):**
   - Briefly show `render.yaml`, `vercel.json`, and `.env.example` files.
