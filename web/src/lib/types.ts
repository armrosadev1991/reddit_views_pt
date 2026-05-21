// Zone is just a string now — see `lib/zones.ts` for the configured set.
export type Zone = string;

export interface PricePoint {
  window_start: string;
  window_end: string;
  zone_code: Zone;
  avg_price_eur_mwh: number;
  min_price_eur_mwh: number | null;
  max_price_eur_mwh: number | null;
  price_zscore: number | null;
  is_price_spike: boolean | null;
  pt_es_spread: number | null;
  alert_type: string;
}

export interface AlertSummary {
  total: number;
  by_type: Record<string, number>;
  by_zone: Record<string, number>;
  latest: string | null;
}

export interface PricesResponse {
  points: PricePoint[];
  latest_per_zone: Record<string, PricePoint>;
  alerts: AlertSummary;
  generated_at: string;
}

export interface GenerationPoint {
  timestamp: string;
  zone: Zone;
  psr_type: string;
  label: string;
  category: string;
  mw: number;
}

export interface GenerationCategoryPoint {
  timestamp: string;
  zone: Zone;
  category: string;
  mw: number;
}

export interface RenewableSharePoint {
  timestamp: string;
  zone: Zone;
  renewable_pct: number | null;
  total_mw: number;
  renewable_mw: number;
}

export interface Co2Point {
  timestamp: string;
  zone: Zone;
  co2_g_per_kwh: number | null;
  total_mw: number;
}

export interface GenerationResponse {
  raw: GenerationPoint[];
  by_category: GenerationCategoryPoint[];
  renewable_share: RenewableSharePoint[];
  co2_intensity: Co2Point[];
  generated_at: string;
}

export interface WsHello {
  type: "hello";
  server_time: string;
  poll_seconds: number;
}

export interface WsPriceUpdate {
  type: "price_update";
  new_points: PricePoint[];
  latest_per_zone: Record<string, PricePoint>;
  alerts: AlertSummary;
}

export type WsMessage = WsHello | WsPriceUpdate;
