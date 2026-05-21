import { useMemo } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtEUR, fmtHour } from "../../lib/format";
import type { PricePoint } from "../../lib/types";

interface Props {
  points: PricePoint[];
  threshold?: number;
  height?: number;
}

export function SpreadBars({ points, threshold = 15, height = 260 }: Props) {
  const data = useMemo(() => {
    return points
      .filter((p) => p.zone_code === "PT" && p.pt_es_spread != null)
      .map((p) => ({
        t: new Date(p.window_start).getTime(),
        spread: p.pt_es_spread!,
      }))
      .sort((a, b) => a.t - b.t);
  }, [points]);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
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
          formatter={(value: number) => [fmtEUR(value), "PT − ES"]}
        />
        <ReferenceLine y={threshold} stroke="#ff5577" strokeDasharray="4 4" />
        <ReferenceLine y={-threshold} stroke="#ff5577" strokeDasharray="4 4" />
        <ReferenceLine y={0} stroke="#243149" />
        <Bar dataKey="spread" isAnimationActive={false} radius={[2, 2, 0, 0]}>
          {data.map((d, i) => (
            <Cell key={i} fill={Math.abs(d.spread) > threshold ? "#ff5577" : "#3aa0ff"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
