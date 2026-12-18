import { RISK_LEVELS } from "../utils/riskColors";

export default function HeatmapControls({
  enabled,
  onToggle,
  hour,
  onHourChange,
  departureIso,
  loading,
}) {
  const displayTime = departureIso
    ? new Date(
        new Date(departureIso).getTime() + hour * 3600 * 1000
      ).toLocaleString([], {
        weekday: "short",
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : `+${hour}h`;

  return (
    <div className="heatmap-overlay">
      <div className="heatmap-header">
        <strong>
          Corridor Weather Heatmap {loading ? "(loading...)" : ""}
        </strong>
        <label style={{ display: "flex", alignItems: "center", gap: "6px", cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => onToggle(e.target.checked)}
          />
          <span>Show Heatmap</span>
        </label>
      </div>

      {enabled && (
        <>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem" }}>
            <span>Forecast Hour: +{hour}h</span>
            <span>{displayTime}</span>
          </div>
          <input
            type="range"
            min={0}
            max={47}
            value={hour}
            onChange={(e) => onHourChange(Number(e.target.value))}
            className="heatmap-slider"
            aria-label="Heatmap forecast hour"
          />
          <div className="heatmap-legend">
            {Object.entries(RISK_LEVELS).map(([lvl, meta]) => (
              <span key={lvl} className="legend-item">
                <span
                  className="legend-dot"
                  style={{ backgroundColor: meta.color }}
                />
                {meta.label}
              </span>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
