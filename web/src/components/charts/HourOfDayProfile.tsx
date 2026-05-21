import { useMemo } from "react";
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { colorForZone, displayForZone, ZONE_CODES } from "../../lib/zones";
import type { PricePoint } from "../../lib/types";

export function HourOfDayProfile({
  points,
  height = 260,
  visibleZones,
}: {
  points: PricePoint[];
  height?: number;
  visibleZones?: string[];
}) {
  const { data, zones } = useMemo(() => {
    const buckets: Record<number, Record<string, number[] | number>> = {};
    const seen = new Set<string>();
    for (let h = 0; h < 24; h++) buckets[h] = { hour: h };
    for (const p of points) {
      const h = new Date(p.window_start).getUTCHours();
      seen.add(p.zone_code);
      const arr = (buckets[h][p.zone_code] as number[] | undefined) ?? [];
      arr.push(p.avg_price_eur_mwh);
      buckets[h][p.zone_code] = arr;
    }
    const z = ZONE_CODES.filter((z) => seen.has(z));
    const data = Object.values(buckets).map((b) => {
      const out: Record<string, number | null> = { hour: b.hour as number };
      for (const code of z) {
        const arr = b[code] as number[] | undefined;
        out[code] = arr && arr.length ? arr.reduce((a, c) => a + c, 0) / arr.length : null;
      }
      return out;
    });
    return { data, zones: z };
  }, [points]);

  const lines = visibleZones ? zones.filter((z) => visibleZones.includes(z)) : zones;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="hour" tickFormatter={(v) => `${v}:00`} />
        <YAxis tickFormatter={(v) => `€${v.toFixed(0)}`} width={50} />
        <Tooltip
          labelFormatter={(v) => `Hour ${v}:00 UTC`}
          formatter={(value: number, name: string) => [`€${value.toFixed(2)}`, displayForZone(name)]}
        />
        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} formatter={(n) => displayForZone(n as string)} />
        {lines.map((z) => (
          <Line
            key={z}
            dataKey={z}
            stroke={colorForZone(z)}
            strokeWidth={2}
            dot={{ r: 2.5 }}
            isAnimationActive={false}
            connectNulls
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
