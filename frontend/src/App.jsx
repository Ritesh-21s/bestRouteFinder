import { useState } from "react";
import { fetchHeatmap, planRoutes } from "./api/client";
import HeatmapControls from "./components/HeatmapControls";
import RouteCard from "./components/RouteCard";
import RouteForm from "./components/RouteForm";
import RouteMap from "./components/RouteMap";

export default function App() {
  const [planResult, setPlanResult] = useState(null);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [heatmapData, setHeatmapData] = useState(null);
  const [heatmapLoading, setHeatmapLoading] = useState(false);
  const [heatmapEnabled, setHeatmapEnabled] = useState(true);
  const [heatmapHour, setHeatmapHour] = useState(0);
  const [departureIso, setDepartureIso] = useState("");

  async function handlePlanSubmit(payload) {
    setLoading(true);
    setError("");
    setPlanResult(null);
    setHeatmapData(null);
    setHeatmapHour(0);
    setDepartureIso(payload.departure_time);

    try {
      const data = await planRoutes(payload);
      setPlanResult(data);
      setSelectedRouteId(data.recommended_route_id);

      // Fetch corridor heatmap in background
      setHeatmapLoading(true);
      fetchHeatmap({
        route_geometries: data.routes.map((r) => r.geometry),
        departure_time: payload.departure_time,
        load_weight_lb: payload.load_weight_lb,
      })
        .then((geo) => setHeatmapData(geo))
        .catch(() => {
          // Non-fatal: routes still work if heatmap fails
        })
        .finally(() => setHeatmapLoading(false));
    } catch (err) {
      setError(err.message || "Failed to plan routes.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="sidebar-header">
          <h1>Weather-Aware Truck Routing</h1>
          <p>Compare up to 3 routes by weather risk, load weight, and ETA</p>
        </div>

        <RouteForm onSubmit={handlePlanSubmit} loading={loading} />

        {error && <div className="error-banner">{error}</div>}

        {loading && (
          <>
            <div className="skeleton" />
            <div className="skeleton" />
            <div className="skeleton" />
          </>
        )}

        {!loading && !planResult && !error && (
          <div style={{ fontSize: "0.85rem", color: "#64748b", padding: "8px 0" }}>
            Enter an origin, destination, departure time, and load weight to
            evaluate weather risk along 3 route alternatives.
          </div>
        )}

        {planResult && (
          <>
            <div
              className={`recommendation-panel ${
                planResult.no_safe_route ? "danger" : ""
              }`}
            >
              <h3>
                {planResult.no_safe_route
                  ? "No Safe Route Available"
                  : `Recommended: Route ${planResult.recommended_route_id}`}
              </h3>
              <p>{planResult.recommendation_reason}</p>
              {planResult.route_note && (
                <p style={{ marginTop: "4px", fontSize: "0.78rem" }}>
                  {planResult.route_note}
                </p>
              )}
            </div>

            {planResult.routes.map((route, idx) => (
              <RouteCard
                key={route.id}
                route={route}
                index={idx}
                isRecommended={route.id === planResult.recommended_route_id}
                isSelected={route.id === selectedRouteId}
                onSelect={setSelectedRouteId}
              />
            ))}
          </>
        )}
      </aside>

      <main className="map-container">
        <RouteMap
          routes={planResult?.routes || []}
          recommendedRouteId={planResult?.recommended_route_id || null}
          selectedRouteId={selectedRouteId}
          onSelectRoute={setSelectedRouteId}
          heatmapData={heatmapData}
          heatmapEnabled={heatmapEnabled}
          heatmapHour={heatmapHour}
        />

        {planResult && (
          <HeatmapControls
            enabled={heatmapEnabled}
            onToggle={setHeatmapEnabled}
            hour={heatmapHour}
            onHourChange={setHeatmapHour}
            departureIso={departureIso}
            loading={heatmapLoading}
          />
        )}
      </main>
    </div>
  );
}
