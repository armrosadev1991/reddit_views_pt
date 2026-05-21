import { useMemo } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { CATEGORY_ORDER, colorForCategory, labelForCategory } from "../../lib/colors";
import { fmtMW } from "../../lib/format";
import type { GenerationCategoryPoint, Zone } from "../../lib/types";

interface Props {
  points: GenerationCategoryPoint[];
  zone: Zone;
  height?: number;
}

export function GenerationDonut({ points, zone, height = 280 }: Props) {
  const { data, total } = useMemo(() => {
    const zonePts = points.filter((p) => p.zone === zone);
    if (zonePts.length === 0) return { data: [], total: 0 };
    const latest = zonePts.reduce(
      (acc, p) => (p.timestamp > acc ? p.timestamp : acc),
      zonePts[0].timestamp,
    );
    const snap = zonePts.filter((p) => p.timestamp === latest);
    const total = snap.reduce((acc, p) => acc + p.mw, 0);
    const data = snap
      .map((p) => ({
        category: p.category,
        label: labelForCategory(p.category),
        mw: p.mw,
        pct: total > 0 ? (p.mw / total) * 100 : 0,
      }))
      .sort(
        (a, b) =>
          CATEGORY_ORDER.indexOf(a.category) - CATEGORY_ORDER.indexOf(b.category),
      );
    return { data, total };
  }, [points, zone]);

  if (data.length === 0) {
    return <div className="text-sm text-muted py-10 text-center">No {zone} data</div>;
  }

  return (
    <div className="relative" style={{ height }}>
      <ResponsiveContainer>
        <PieChart>
          <Pie
            data={data}
            dataKey="mw"
            nameKey="label"
            innerRadius="58%"
            outerRadius="92%"
            stroke="#0b0f17"
            strokeWidth={2}
            isAnimationActive={false}
          >
            {data.map((d) => (
              <Cell key={d.category} fill={colorForCategory(d.category)} />
            ))}
          </Pie>
          <Tooltip
            formatter={(value: number, _name, p) => [
              `${fmtMW(value)} (${(p.payload.pct as number).toFixed(1)}%)`,
              p.payload.label,
            ]}
          />
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-xs text-muted uppercase tracking-wider">{zone} now</span>
        <span className="text-2xl font-semibold tabular-nums">{fmtMW(total)}</span>
      </div>
    </div>
  );
}
