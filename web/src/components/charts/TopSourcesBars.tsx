import { useMemo } from "react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { colorForCategory } from "../../lib/colors";
import { fmtMW } from "../../lib/format";
import type { GenerationPoint, Zone } from "../../lib/types";

interface Props {
  points: GenerationPoint[];
  zone: Zone;
  height?: number;
}

export function TopSourcesBars({ points, zone, height = 320 }: Props) {
  const data = useMemo(() => {
    const zonePts = points.filter((p) => p.zone === zone && p.mw > 0);
    if (zonePts.length === 0) return [];
    const latest = zonePts.reduce(
      (acc, p) => (p.timestamp > acc ? p.timestamp : acc),
      zonePts[0].timestamp,
    );
    return zonePts
      .filter((p) => p.timestamp === latest)
      .sort((a, b) => b.mw - a.mw)
      .map((p) => ({
        label: p.label,
        category: p.category,
        mw: p.mw,
      }));
  }, [points, zone]);

  if (data.length === 0) {
    return <div className="text-sm text-muted py-10 text-center">No {zone} data</div>;
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 6, right: 30, left: 10, bottom: 0 }}>
        <YAxis type="category" dataKey="label" width={150} tick={{ fontSize: 11 }} />
        <XAxis type="number" tickFormatter={(v) => `${(v / 1000).toFixed(1)}k`} />
        <Tooltip
          formatter={(v: number) => [fmtMW(v), "MW"]}
          labelFormatter={(label) => label}
        />
        <Bar dataKey="mw" isAnimationActive={false} radius={[0, 4, 4, 0]}>
          {data.map((d, i) => (
            <Cell key={i} fill={colorForCategory(d.category)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
