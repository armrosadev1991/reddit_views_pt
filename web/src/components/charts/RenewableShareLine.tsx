import { useMemo } from "react";
import {
  Area, AreaChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { colorForZone, displayForZone } from "../../lib/zones";
import { pivotByTimestamp } from "../../lib/series";
import { fmtHour } from "../../lib/format";
import type { RenewableSharePoint } from "../../lib/types";

export function RenewableShareLine({
  points,
  height = 260,
  visibleZones,
}: {
  points: RenewableSharePoint[];
  height?: number;
  visibleZones?: string[];
}) {
  const { data, zones } = useMemo(
    () => pivotByTimestamp(points, "renewable_pct"),
    [points],
  );

  if (data.length === 0) {
    return <div className="text-sm text-muted py-10 text-center">No data</div>;
  }

  const series = visibleZones ? zones.filter((z) => visibleZones.includes(z)) : zones;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <defs>
          {series.map((z) => (
            <linearGradient key={z} id={`grad-${z}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colorForZone(z)} stopOpacity={0.35} />
              <stop offset="100%" stopColor={colorForZone(z)} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          type="number"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(v) => fmtHour(new Date(v).toISOString())}
          minTickGap={60}
        />
        <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} width={45} />
        <Tooltip
          labelFormatter={(v) => fmtHour(new Date(v as number).toISOString())}
          formatter={(v: number, name: string) => [`${v.toFixed(1)}%`, displayForZone(name)]}
        />
        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} formatter={(n) => displayForZone(n as string)} />
        {series.map((z) => (
          <Area
            key={z}
            type="monotone"
            dataKey={z}
            stroke={colorForZone(z)}
            fill={`url(#grad-${z})`}
            strokeWidth={2}
            isAnimationActive={false}
            connectNulls
          />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}
