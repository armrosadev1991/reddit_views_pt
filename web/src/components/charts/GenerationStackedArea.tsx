import { useMemo } from "react";
import {
  Area, AreaChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { CATEGORY_ORDER, colorForCategory, labelForCategory } from "../../lib/colors";
import { fmtHour } from "../../lib/format";
import type { GenerationCategoryPoint, Zone } from "../../lib/types";

interface Props {
  points: GenerationCategoryPoint[];
  zone: Zone;
  height?: number;
}

export function GenerationStackedArea({ points, zone, height = 320 }: Props) {
  const { data, categories } = useMemo(() => {
    const zonePts = points.filter((p) => p.zone === zone);
    const tsMap = new Map<number, Record<string, number | string>>();
    const cats = new Set<string>();
    for (const p of zonePts) {
      cats.add(p.category);
      const t = new Date(p.timestamp).getTime();
      const row = tsMap.get(t) ?? { t };
      (row as Record<string, number>)[p.category] = p.mw;
      tsMap.set(t, row);
    }
    const ordered = CATEGORY_ORDER.filter((c) => cats.has(c));
    const data = Array.from(tsMap.values()).sort(
      (a, b) => (a.t as number) - (b.t as number),
    );
    return { data, categories: ordered };
  }, [points, zone]);

  if (data.length === 0) {
    return <div className="text-sm text-muted py-10 text-center">No {zone} data</div>;
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="t"
          type="number"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(v) => fmtHour(new Date(v).toISOString())}
          minTickGap={60}
        />
        <YAxis tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} width={50} />
        <Tooltip
          labelFormatter={(v) => fmtHour(new Date(v as number).toISOString())}
          formatter={(value: number, name: string) => [
            `${value.toLocaleString("en-US", { maximumFractionDigits: 0 })} MW`,
            labelForCategory(name),
          ]}
        />
        <Legend
          wrapperStyle={{ fontSize: 11, paddingTop: 4 }}
          formatter={(v) => labelForCategory(v as string)}
        />
        {categories.map((c) => (
          <Area
            key={c}
            type="monotone"
            dataKey={c}
            stackId="1"
            stroke={colorForCategory(c)}
            fill={colorForCategory(c)}
            fillOpacity={0.85}
            isAnimationActive={false}
          />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}
