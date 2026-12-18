const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function handleResponse(res) {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      data.detail ||
      (typeof data === "object" ? Object.values(data).flat().join(" ") : "") ||
      `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

export async function geocodePlaces(query) {
  if (!query || query.trim().length < 2) return [];
  const res = await fetch(
    `${API_BASE}/api/geocode?q=${encodeURIComponent(query.trim())}`
  );
  const data = await handleResponse(res);
  return data.results || [];
}

export async function planRoutes(payload) {
  const res = await fetch(`${API_BASE}/api/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function fetchHeatmap(payload) {
  const res = await fetch(`${API_BASE}/api/heatmap`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}
