// Helpers to pivot long-format zone series into wide-format rows that Recharts
// likes ({ t, PT, ES, FR, ... }).

import { ZONE_CODES } from "./zones";

interface LongRow {
  timestamp: string;
  zone: string;
}

interface Pivoted {
  data: Record<string, number | null | undefined>[];
  zones: string[];
}

export function pivotByTimestamp<R extends LongRow>(
  rows: R[],
  field: keyof R,
): Pivoted {
  const map = new Map<number, Record<string, number | null | undefined>>();
  const zonesSeen = new Set<string>();
  for (const r of rows) {
    const t = new Date(r.timestamp).getTime();
    const row = map.get(t) ?? { t };
    const value = r[field] as unknown;
    row[r.zone] = value == null ? null : (value as number);
    zonesSeen.add(r.zone);
    map.set(t, row);
  }
  // Preserve registry order so colors and stacking are stable across pages.
  const zones = ZONE_CODES.filter((z) => zonesSeen.has(z));
  const data = Array.from(map.values()).sort(
    (a, b) => (a.t as number) - (b.t as number),
  );
  return { data, zones };
}

interface WindowRow {
  window_start: string;
  zone_code: string;
}

export function pivotByWindow<R extends WindowRow>(
  rows: R[],
  field: keyof R,
): Pivoted {
  const map = new Map<number, Record<string, number | null | undefined>>();
  const zonesSeen = new Set<string>();
  for (const r of rows) {
    const t = new Date(r.window_start).getTime();
    const row = map.get(t) ?? { t };
    const value = r[field] as unknown;
    row[r.zone_code] = value == null ? null : (value as number);
    zonesSeen.add(r.zone_code);
    map.set(t, row);
  }
  const zones = ZONE_CODES.filter((z) => zonesSeen.has(z));
  const data = Array.from(map.values()).sort(
    (a, b) => (a.t as number) - (b.t as number),
  );
  return { data, zones };
}

export function zonesPresent<T extends { zone?: string; zone_code?: string }>(rows: T[]): string[] {
  const seen = new Set<string>();
  for (const r of rows) {
    const z = (r as any).zone ?? (r as any).zone_code;
    if (z) seen.add(z);
  }
  return ZONE_CODES.filter((z) => seen.has(z));
}
