import { useMemo } from "react";
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { colorForZone, displayForZone } from "../../lib/zones";
import { pivotByWindow } from "../../lib/series";
import { fmtEUR, fmtHour } from "../../lib/format";
import type { PricePoint } from "../../lib/types";

interface Props {
  points: PricePoint[];
  height?: number;
  visibleZones?: string[];
}

export function PriceLine({ points, height = 300, visibleZones }: Props) {
  const { data, zones } = useMemo(
    () => pivotByWindow(points, "avg_price_eur_mwh"),
    [points],
  );
  const lines = visibleZones ? zones.filter((z) => visibleZones.includes(z)) : zones;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          type="number"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(v) => fmtHour(new Date(v).toISOString())}
          minTickGap={50}
        />
        <YAxis tickFormatter={(v) => `€${v.toFixed(0)}`} width={50} />
        <Tooltip
          labelFormatter={(v) => fmtHour(new Date(v as number).toISOString())}
          formatter={(value: number, name: string) => [fmtEUR(value), displayForZone(name)]}
        />
        <Legend wrapperStyle={{ fontSize: 11, paddingTop: 4 }} formatter={(n) => displayForZone(n as string)} />
        {lines.map((z) => (
          <Line
            key={z}
            type="monotone"
            dataKey={z}
            stroke={colorForZone(z)}
            strokeWidth={2}
            dot={false}
            connectNulls
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
