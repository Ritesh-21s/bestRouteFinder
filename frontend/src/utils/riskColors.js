export const RISK_LEVELS = {
  0: { label: "Low", color: "#22c55e", textColor: "#052e16" },
  1: { label: "Moderate", color: "#eab308", textColor: "#422006" },
  2: { label: "High", color: "#f97316", textColor: "#431407" },
  3: { label: "Severe", color: "#ef4444", textColor: "#ffffff" },
  4: { label: "No Travel", color: "#450a0a", textColor: "#fecaca" },
};

export const ROUTE_LINE_COLORS = ["#2563eb", "#7c3aed", "#0d9488"];

export function getRiskMeta(level) {
  return RISK_LEVELS[level] || RISK_LEVELS[0];
}

export function formatDuration(minutes) {
  const hrs = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  if (hrs === 0) return `${mins}m`;
  return `${hrs}h ${mins}m`;
}
