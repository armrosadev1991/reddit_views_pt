import { useMemo } from "react";
import {
  Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { colorForZone, displayForZone, ZONE_CODES } from "../../lib/zones";
import type { PricePoint } from "../../lib/types";

const BIN_SIZE = 5;

export function PriceHistogram({
  points,
  height = 260,
  visibleZones,
}: {
  points: PricePoint[];
  height?: number;
  visibleZones?: string[];
}) {
  const { data, zones } = useMemo(() => {
    if (points.length === 0) return { data: [], zones: [] };
    const prices = points.map((p) => p.avg_price_eur_mwh);
    const min = Math.floor(Math.min(...prices) / BIN_SIZE) * BIN_SIZE;
    const max = Math.ceil(Math.max(...prices) / BIN_SIZE) * BIN_SIZE;
    const seen = new Set<string>();
    for (const p of points) seen.add(p.zone_code);
    const z = ZONE_CODES.filter((c) => seen.has(c));
    const bins: Record<string, number>[] = [];
    for (let b = min; b <= max; b += BIN_SIZE) {
      const row: Record<string, number> = { bin: b };
      for (const c of z) row[c] = 0;
      bins.push(row);
    }
    for (const p of points) {
      const idx = Math.min(bins.length - 1, Math.floor((p.avg_price_eur_mwh - min) / BIN_SIZE));
      if (idx >= 0) bins[idx][p.zone_code] = (bins[idx][p.zone_code] ?? 0) + 1;
    }
    return { data: bins, zones: z };
  }, [points]);

  const series = visibleZones ? zones.filter((z) => visibleZones.includes(z)) : zones;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="bin" tickFormatter={(v) => `€${v}`} />
        <YAxis allowDecimals={false} width={40} />
        <Tooltip
          labelFormatter={(v) => `€${v}–€${(v as number) + BIN_SIZE}/MWh`}
          formatter={(value: number, name: string) => [`${value} hours`, displayForZone(name)]}
        />
        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} formatter={(n) => displayForZone(n as string)} />
        {series.map((z) => (
          <Bar
            key={z}
            dataKey={z}
            fill={colorForZone(z)}
            opacity={0.85}
            isAnimationActive={false}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
