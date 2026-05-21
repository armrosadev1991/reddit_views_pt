import { useMemo } from "react";
import type { PricePoint, Zone } from "../../lib/types";
import { fmtEUR } from "../../lib/format";

interface Props {
  points: PricePoint[];
  zone: Zone;
}

interface Cell {
  day: string;
  hour: number;
  price: number | null;
}

const HOURS = Array.from({ length: 24 }, (_, i) => i);

function colorScale(v: number, min: number, max: number) {
  if (max === min) return "rgb(60, 50, 100)";
  const t = (v - min) / (max - min);
  // simple inferno-ish ramp: deep purple → red → orange → yellow
  const stops: [number, number[]][] = [
    [0.0, [13, 8, 35]],
    [0.25, [85, 15, 109]],
    [0.5, [187, 55, 84]],
    [0.75, [241, 122, 48]],
    [1.0, [252, 254, 164]],
  ];
  for (let i = 1; i < stops.length; i++) {
    if (t <= stops[i][0]) {
      const [t0, c0] = stops[i - 1];
      const [t1, c1] = stops[i];
      const local = (t - t0) / (t1 - t0);
      const c = c0.map((cc, j) => Math.round(cc + (c1[j] - cc) * local));
      return `rgb(${c[0]}, ${c[1]}, ${c[2]})`;
    }
  }
  return "rgb(252,254,164)";
}

export function PriceHeatmap({ points, zone }: Props) {
  const { days, cells, min, max } = useMemo(() => {
    const filtered = points.filter((p) => p.zone_code === zone);
    const dayMap = new Map<string, Map<number, number>>();
    let mn = Infinity;
    let mx = -Infinity;
    for (const p of filtered) {
      const d = new Date(p.window_start);
      const day = d.toISOString().slice(0, 10);
      const hour = d.getUTCHours();
      const m = dayMap.get(day) ?? new Map<number, number>();
      m.set(hour, p.avg_price_eur_mwh);
      dayMap.set(day, m);
      mn = Math.min(mn, p.avg_price_eur_mwh);
      mx = Math.max(mx, p.avg_price_eur_mwh);
    }
    const days = Array.from(dayMap.keys()).sort();
    const cells: Cell[][] = days.map((day) => {
      const m = dayMap.get(day)!;
      return HOURS.map((h) => ({ day, hour: h, price: m.get(h) ?? null }));
    });
    return { days, cells, min: mn, max: mx };
  }, [points, zone]);

  if (days.length === 0) {
    return <div className="text-sm text-muted py-6 text-center">No data for {zone}</div>;
  }

  return (
    <div className="text-xs overflow-x-auto">
      <div className="inline-block min-w-full">
        <div className="grid" style={{ gridTemplateColumns: `60px repeat(24, 1fr)`, gap: 2 }}>
          <div />
          {HOURS.map((h) => (
            <div key={h} className="text-center text-muted text-[10px] tabular-nums">
              {h}
            </div>
          ))}
          {cells.map((row, ri) => (
            <RowFragment key={days[ri]} day={days[ri]} row={row} min={min} max={max} />
          ))}
        </div>
        <div className="flex items-center gap-2 mt-3 text-muted">
          <span>{fmtEUR(min)}</span>
          <div
            className="h-2 flex-1 rounded"
            style={{
              background:
                "linear-gradient(to right, rgb(13,8,35), rgb(85,15,109), rgb(187,55,84), rgb(241,122,48), rgb(252,254,164))",
            }}
          />
          <span>{fmtEUR(max)}</span>
        </div>
      </div>
    </div>
  );
}

function RowFragment({
  day, row, min, max,
}: { day: string; row: Cell[]; min: number; max: number }) {
  return (
    <>
      <div className="text-muted text-[10px] tabular-nums self-center pr-2 text-right">
        {day.slice(5)}
      </div>
      {row.map((c) => (
        <div
          key={c.hour}
          title={c.price != null ? `${day} ${c.hour}:00 · ${fmtEUR(c.price)}` : `${day} ${c.hour}:00 · no data`}
          className="h-6 rounded-sm"
          style={{
            background: c.price == null ? "#1d2941" : colorScale(c.price, min, max),
          }}
        />
      ))}
    </>
  );
}
