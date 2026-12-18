import { formatDuration, RISK_LEVELS, ROUTE_LINE_COLORS } from "../utils/riskColors";

export default function RouteCard({
  route,
  index,
  isRecommended,
  isSelected,
  onSelect,
}) {
  const color = ROUTE_LINE_COLORS[index % ROUTE_LINE_COLORS.length];
  const { summary } = route;
  const totalMiles = route.distance_miles || 1;
  const arrivalStr = new Date(route.arrival_time).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const segments = [
    { miles: summary.low_miles, color: RISK_LEVELS[0].color, label: "Low" },
    { miles: summary.moderate_miles, color: RISK_LEVELS[1].color, label: "Moderate" },
    { miles: summary.high_miles, color: RISK_LEVELS[2].color, label: "High" },
    { miles: summary.severe_miles, color: RISK_LEVELS[3].color, label: "Severe" },
    { miles: summary.no_travel_miles, color: RISK_LEVELS[4].color, label: "No Travel" },
  ];

  return (
    <div
      className={`route-card ${isSelected ? "selected" : ""}`}
      onClick={() => onSelect(route.id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") onSelect(route.id);
      }}
    >
      <div className="route-card-header">
        <div className="route-title">
          <span className="route-swatch" style={{ backgroundColor: color }} />
          <span>Route {route.id}</span>
        </div>
        <div style={{ display: "flex", gap: "6px" }}>
          {summary.has_no_travel && (
            <span className="badge-notravel">No Travel</span>
          )}
          {isRecommended && (
            <span className="badge-recommended">Recommended</span>
          )}
        </div>
      </div>

      <div className="route-stats">
        <div>
          <span>Distance</span>
          <strong>{route.distance_miles.toFixed(0)} mi</strong>
        </div>
        <div>
          <span>Duration</span>
          <strong>{formatDuration(route.duration_minutes)}</strong>
        </div>
        <div>
          <span>Arrival</span>
          <strong>{arrivalStr}</strong>
        </div>
        <div>
          <span>Severe</span>
          <strong>{summary.severe_miles.toFixed(0)} mi</strong>
        </div>
        <div>
          <span>High</span>
          <strong>{summary.high_miles.toFixed(0)} mi</strong>
        </div>
        <div>
          <span>Avg Risk</span>
          <strong>{summary.avg_risk.toFixed(2)}</strong>
        </div>
      </div>

      <div className="mini-risk-bar" title="Mile distribution by risk level">
        {segments.map((seg) =>
          seg.miles > 0 ? (
            <div
              key={seg.label}
              style={{
                width: `${(seg.miles / totalMiles) * 100}%`,
                backgroundColor: seg.color,
              }}
              title={`${seg.label}: ${seg.miles} mi`}
            />
          ) : null
        )}
      </div>
    </div>
  );
}
