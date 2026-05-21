import { useMemo, useState } from "react";
import { Card } from "../components/Card";
import { KpiCard } from "../components/KpiCard";
import { LoadingCard } from "../components/EmptyState";
import { AlertsTable } from "../components/AlertsTable";
import { ZoneStrip } from "../components/ZoneStrip";
import { ZoneFilter } from "../components/ZoneFilter";
import { PriceLine } from "../components/charts/PriceLine";
import { SpreadBars } from "../components/charts/SpreadBars";
import { HourOfDayProfile } from "../components/charts/HourOfDayProfile";
import { PriceHistogram } from "../components/charts/PriceHistogram";
import { PriceHeatmap } from "../components/charts/PriceHeatmap";
import { usePriceLive } from "../lib/live-context";
import { usePricesPolling } from "../lib/hooks";
import { fmtEUR } from "../lib/format";
import { ZONES, ZONE_CODES } from "../lib/zones";
import type { PricePoint } from "../lib/types";

export default function Prices() {
  const live = usePriceLive();
  const fallback = usePricesPolling(live.state !== "open" && live.data === null);
  const prices = live.data ?? fallback.data ?? null;

  const [selected, setSelected] = useState<Set<string>>(() => new Set(ZONE_CODES));
  const [type, setType] = useState<"ALL" | "PRICE_SPIKE" | "SPREAD_ALERT">("ALL");

  const filtered = useMemo(
    () => (prices?.points ?? []).filter((p) => selected.has(p.zone_code)),
    [prices, selected],
  );

  const alertsAll = useMemo(
    () => (prices?.points ?? []).filter((p) => p.alert_type !== "NONE"),
    [prices],
  );
  const alertsFiltered = useMemo(
    () =>
      alertsAll
        .filter((p) => selected.has(p.zone_code))
        .filter((p) => (type === "ALL" ? true : p.alert_type === type))
        .sort((a, b) => +new Date(b.window_start) - +new Date(a.window_start)),
    [alertsAll, selected, type],
  );

  // Highest / lowest mean across selected zones
  const stats = useMemo(() => {
    const out: { zone: string; mean: number; min: number; max: number }[] = [];
    for (const z of ZONES) {
      if (!selected.has(z.code)) continue;
      const arr = (prices?.points ?? []).filter((p) => p.zone_code === z.code);
      if (arr.length === 0) continue;
      const ps = arr.map((p) => p.avg_price_eur_mwh);
      out.push({
        zone: z.code,
        mean: ps.reduce((a, c) => a + c, 0) / ps.length,
        min: Math.min(...ps),
        max: Math.max(...ps),
      });
    }
    return out;
  }, [prices, selected]);

  const cheapest = stats.length ? stats.reduce((a, c) => (c.mean < a.mean ? c : a)) : null;
  const priciest = stats.length ? stats.reduce((a, c) => (c.mean > a.mean ? c : a)) : null;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Prices</h1>
          <p className="text-sm text-muted">
            Day-ahead price analytics from the Gold Delta layer · streaming live across {ZONES.length} zones.
          </p>
        </div>
        <ZoneFilter selected={selected} onChange={setSelected} />
      </header>

      <ZoneStrip latest={prices?.latest_per_zone ?? {}} />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiCard
          label="Cheapest (mean)"
          accent="ok"
          value={cheapest ? `${cheapest.zone} · ${fmtEUR(cheapest.mean)}` : "—"}
        />
        <KpiCard
          label="Priciest (mean)"
          accent="warn"
          value={priciest ? `${priciest.zone} · ${fmtEUR(priciest.mean)}` : "—"}
        />
        <KpiCard label="PT − ES spread" value={fmtEUR(prices?.latest_per_zone?.PT?.pt_es_spread)} />
        <KpiCard
          label="Alerts (total)"
          accent={prices?.alerts.total ? "warn" : "ok"}
          value={prices?.alerts.total ?? 0}
        />
      </div>

      <Card title="Hourly average price" subtitle="Streamed live from the Gold layer">
        {filtered.length > 0 ? <PriceLine points={filtered} height={360} /> : <LoadingCard />}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card title="Hour-of-day profile" subtitle="Average price by hour, UTC">
          <HourOfDayProfile points={filtered} height={280} />
        </Card>
        <Card title="Price distribution" subtitle="How often each band shows up">
          <PriceHistogram points={filtered} height={280} />
        </Card>
      </div>

      <Card title="Day × hour heatmaps" subtitle="One heatmap per selected zone — hot cells = expensive hours">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {ZONES.filter((z) => selected.has(z.code)).map((z) => (
            <div key={z.code}>
              <h3 className="text-xs text-muted mb-1">{z.code} — {z.display}</h3>
              <PriceHeatmap points={prices?.points ?? []} zone={z.code} />
            </div>
          ))}
        </div>
      </Card>

      <Card title="PT − ES spread" subtitle="Red = beyond ±€15 alert threshold (Iberian pair only)">
        <SpreadBars points={prices?.points ?? []} threshold={15} height={260} />
      </Card>

      <Card
        title="Anomaly alerts"
        right={
          <div className="flex gap-1">
            {(["ALL", "PRICE_SPIKE", "SPREAD_ALERT"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setType(t)}
                className={`px-2 py-1 rounded border text-[11px] ${
                  type === t
                    ? "bg-warn/15 text-warn border-warn/40"
                    : "border-edge text-muted hover:text-ink"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        }
      >
        <AlertsTable rows={alertsFiltered as PricePoint[]} maxHeight={400} />
      </Card>
    </div>
  );
}
