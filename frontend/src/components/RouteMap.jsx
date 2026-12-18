import { useEffect, useMemo, useRef, useState } from "react";
import Map, { Layer, Popup, Source } from "react-map-gl";
import { getRiskMeta, ROUTE_LINE_COLORS } from "../utils/riskColors";

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_ACCESS_TOKEN || "";

export default function RouteMap({
  routes,
  recommendedRouteId,
  selectedRouteId,
  onSelectRoute,
  heatmapData,
  heatmapEnabled,
  heatmapHour,
}) {
  const mapRef = useRef(null);
  const [popupInfo, setPopupInfo] = useState(null);

  // Fit bounds whenever routes update
  useEffect(() => {
    if (!routes.length || !mapRef.current) return;
    let minLon = Infinity;
    let minLat = Infinity;
    let maxLon = -Infinity;
    let maxLat = -Infinity;

    for (const r of routes) {
      for (const [lon, lat] of r.geometry.coordinates) {
        if (lon < minLon) minLon = lon;
        if (lat < minLat) minLat = lat;
        if (lon > maxLon) maxLon = lon;
        if (lat > maxLat) maxLat = lat;
      }
    }
    if (Number.isFinite(minLon)) {
      mapRef.current.fitBounds(
        [
          [minLon, minLat],
          [maxLon, maxLat],
        ],
        { padding: 60, duration: 800 }
      );
    }
  }, [routes]);

  const routesGeoJson = useMemo(() => {
    return {
      type: "FeatureCollection",
      features: routes.map((r, idx) => ({
        type: "Feature",
        geometry: r.geometry,
        properties: {
          id: r.id,
          color: ROUTE_LINE_COLORS[idx % ROUTE_LINE_COLORS.length],
          isRecommended: r.id === recommendedRouteId,
          isSelected: r.id === selectedRouteId,
        },
      })),
    };
  }, [routes, recommendedRouteId, selectedRouteId]);

  const checkpointsGeoJson = useMemo(() => {
    const features = [];
    for (const r of routes) {
      // Show checkpoints for selected route (or all if none selected)
      if (selectedRouteId && r.id !== selectedRouteId) continue;
      for (const cp of r.checkpoints) {
        features.push({
          type: "Feature",
          geometry: { type: "Point", coordinates: [cp.lon, cp.lat] },
          properties: {
            routeId: r.id,
            mile_marker: cp.mile_marker,
            eta: cp.eta,
            wind_mph: cp.wind_mph,
            rain_in_hr: cp.rain_in_hr,
            snow_in_hr: cp.snow_in_hr,
            risk_level: cp.risk_level,
            risk_label: cp.risk_label,
            rule: cp.rule,
            forecast_clamped: cp.forecast_clamped,
          },
        });
      }
    }
    return { type: "FeatureCollection", features };
  }, [routes, selectedRouteId]);

  const heatmapLayer = useMemo(
    () => ({
      id: "weather-heatmap",
      type: "heatmap",
      paint: {
        "heatmap-weight": ["coalesce", ["get", `h${heatmapHour}`], 0],
        "heatmap-intensity": 1.4,
        "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 3, 45, 6, 65, 9, 90],
        "heatmap-opacity": 0.65,
        "heatmap-color": [
          "interpolate",
          ["linear"],
          ["heatmap-density"],
          0,
          "rgba(0,0,0,0)",
          0.2,
          "#22c55e",
          0.45,
          "#eab308",
          0.7,
          "#f97316",
          0.88,
          "#ef4444",
          1.0,
          "#450a0a",
        ],
      },
    }),
    [heatmapHour]
  );

  function handleMapClick(e) {
    const feature = e.features?.[0];
    if (!feature) {
      setPopupInfo(null);
      return;
    }
    if (feature.layer.id === "checkpoint-circles") {
      const [lon, lat] = feature.geometry.coordinates;
      setPopupInfo({ lon, lat, ...feature.properties });
    } else if (feature.layer.id === "route-lines") {
      onSelectRoute(feature.properties.id);
    }
  }

  if (!MAPBOX_TOKEN) {
    return (
      <div
        style={{
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "#e2e8f0",
          color: "#334155",
          padding: "24px",
          textAlign: "center",
        }}
      >
        <div>
          <h3>Mapbox Token Missing</h3>
          <p style={{ marginTop: "8px", fontSize: "0.9rem" }}>
            Set <code>VITE_MAPBOX_ACCESS_TOKEN</code> in <code>frontend/.env</code> to
            render the interactive map.
          </p>
        </div>
      </div>
    );
  }

  return (
    <Map
      ref={mapRef}
      mapboxAccessToken={MAPBOX_TOKEN}
      initialViewState={{ longitude: -98.5, latitude: 39.5, zoom: 4 }}
      style={{ width: "100%", height: "100%" }}
      mapStyle="mapbox://styles/mapbox/streets-v12"
      interactiveLayerIds={["route-lines", "checkpoint-circles"]}
      onClick={handleMapClick}
    >
      {heatmapEnabled && heatmapData && (
        <Source id="heatmap-source" type="geojson" data={heatmapData}>
          <Layer {...heatmapLayer} />
        </Source>
      )}

      <Source id="routes-source" type="geojson" data={routesGeoJson}>
        <Layer
          id="route-lines"
          type="line"
          paint={{
            "line-color": ["get", "color"],
            "line-width": [
              "case",
              ["get", "isRecommended"],
              6,
              ["get", "isSelected"],
              5,
              3,
            ],
            "line-opacity": [
              "case",
              ["get", "isSelected"],
              0.95,
              ["get", "isRecommended"],
              0.9,
              0.55,
            ],
          }}
        />
      </Source>

      <Source id="checkpoints-source" type="geojson" data={checkpointsGeoJson}>
        <Layer
          id="checkpoint-circles"
          type="circle"
          paint={{
            "circle-radius": 6,
            "circle-stroke-width": 1.5,
            "circle-stroke-color": "#ffffff",
            "circle-color": [
              "match",
              ["get", "risk_level"],
              0,
              "#22c55e",
              1,
              "#eab308",
              2,
              "#f97316",
              3,
              "#ef4444",
              4,
              "#450a0a",
              "#22c55e",
            ],
          }}
        />
      </Source>

      {popupInfo && (
        <Popup
          longitude={popupInfo.lon}
          latitude={popupInfo.lat}
          anchor="bottom"
          onClose={() => setPopupInfo(null)}
          closeOnClick={false}
        >
          <div style={{ fontSize: "0.78rem", lineHeight: 1.4, maxWidth: "220px" }}>
            <div style={{ fontWeight: 700, marginBottom: "4px" }}>
              Route {popupInfo.routeId} · Mile {popupInfo.mile_marker}
            </div>
            <div>
              <strong>ETA:</strong>{" "}
              {new Date(popupInfo.eta).toLocaleString([], {
                month: "short",
                day: "numeric",
                hour: "2-digit",
                minute: "2-digit",
              })}
            </div>
            <div>
              <strong>Risk:</strong>{" "}
              <span
                style={{
                  color: getRiskMeta(popupInfo.risk_level).color,
                  fontWeight: 700,
                }}
              >
                {popupInfo.risk_label}
              </span>
            </div>
            <div>
              <strong>Wind:</strong> {popupInfo.wind_mph} mph ·{" "}
              <strong>Rain:</strong> {popupInfo.rain_in_hr} in/hr ·{" "}
              <strong>Snow:</strong> {popupInfo.snow_in_hr} in/hr
            </div>
            <div style={{ marginTop: "4px", color: "#475569" }}>
              {popupInfo.rule}
            </div>
            {popupInfo.forecast_clamped && (
              <div style={{ color: "#b45309", marginTop: "2px" }}>
                * Forecast clamped to 72h horizon
              </div>
            )}
          </div>
        </Popup>
      )}
    </Map>
  );
}
