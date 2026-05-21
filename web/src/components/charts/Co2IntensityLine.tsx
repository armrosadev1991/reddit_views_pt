import { useMemo } from "react";
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { colorForZone, displayForZone } from "../../lib/zones";
import { pivotByTimestamp } from "../../lib/series";
import { fmtHour } from "../../lib/format";
import type { Co2Point } from "../../lib/types";

export function Co2IntensityLine({
  points,
  height = 260,
  visibleZones,
}: {
  points: Co2Point[];
  height?: number;
  visibleZones?: string[];
}) {
  const { data, zones } = useMemo(
    () => pivotByTimestamp(points, "co2_g_per_kwh"),
    [points],
  );

  if (data.length === 0) {
    return <div className="text-sm text-muted py-10 text-center">No data</div>;
  }

  const series = visibleZones ? zones.filter((z) => visibleZones.includes(z)) : zones;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          type="number"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(v) => fmtHour(new Date(v).toISOString())}
          minTickGap={60}
        />
        <YAxis tickFormatter={(v) => `${Math.round(v as number)}`} width={45} />
        <Tooltip
          labelFormatter={(v) => fmtHour(new Date(v as number).toISOString())}
          formatter={(v: number, name: string) => [`${Math.round(v)} g/kWh`, displayForZone(name)]}
        />
        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} formatter={(n) => displayForZone(n as string)} />
        {series.map((z) => (
          <Line
            key={z}
            dataKey={z}
            stroke={colorForZone(z)}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
            connectNulls
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
