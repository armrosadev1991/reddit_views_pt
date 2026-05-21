import type { GenerationResponse, PricesResponse } from "./types";

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { ...init, headers: { Accept: "application/json" } });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText} — ${body.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

export const api = {
  prices: (params: { zone?: string; limit?: number } = {}) => {
    const search = new URLSearchParams();
    if (params.zone) search.set("zone", params.zone);
    if (params.limit) search.set("limit", String(params.limit));
    const q = search.toString();
    return getJson<PricesResponse>(`/api/prices${q ? `?${q}` : ""}`);
  },

  generation: (params: { hoursBack?: number } = {}) => {
    const search = new URLSearchParams();
    if (params.hoursBack) search.set("hours_back", String(params.hoursBack));
    const q = search.toString();
    return getJson<GenerationResponse>(`/api/generation${q ? `?${q}` : ""}`);
  },

  health: () => getJson<{ status: string }>("/api/health"),
};
