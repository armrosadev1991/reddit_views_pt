import { useEffect, useMemo } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Card } from "../components/Card";
import { KpiCard } from "../components/KpiCard";
import { EuropeMap } from "../components/EuropeMap";
import { AlertsTable } from "../components/AlertsTable";
import { ZoneStrip } from "../components/ZoneStrip";
import { LoadingCard, EmptyState } from "../components/EmptyState";
import { PriceLine } from "../components/charts/PriceLine";
import { GenerationDonut } from "../components/charts/GenerationDonut";
import { RenewableShareLine } from "../components/charts/RenewableShareLine";
import { usePriceLive } from "../lib/live-context";
import { useGeneration, usePricesPolling } from "../lib/hooks";
import { ZONES } from "../lib/zones";
import { fmtEUR, fmtGCO2, fmtPct } from "../lib/format";
import type { PricePoint } from "../lib/types";

export default function Overview() {
  const live = usePriceLive();
  const fallback = usePricesPolling(live.state !== "open" && live.data === null);
  const prices = live.data ?? fallback.data ?? null;

  const qc = useQueryClient();
  useEffect(() => {
    qc.invalidateQueries({ queryKey: ["generation"] });
  }, [qc]);

  const gen = useGeneration(24);

  const recentAlerts = useMemo(
    () =>
      (prices?.points ?? [])
        .filter((p) => p.alert_type && p.alert_type !== "NONE")
        .slice(-10)
        .reverse(),
    [prices],
  );

  // Map { zone → latest price string } for the map overlay
  const mapValues = useMemo(() => {
    const out: Record<string, string> = {};
    for (const z of ZONES) {
      const p = prices?.latest_per_zone?.[z.code];
      if (p) out[z.code] = fmtEUR(p.avg_price_eur_mwh);
    }
    return out;
  }, [prices]);

  // Aggregate KPIs across configured zones
  const renewKpi = useMemo(() => weightedKpi(gen.data?.renewable_share, "renewable_pct"), [gen.data]);
  const co2Kpi = useMemo(() => weightedKpi(gen.data?.co2_intensity, "co2_g_per_kwh"), [gen.data]);

  const ptesSpread = prices?.latest_per_zone?.PT?.pt_es_spread ?? null;

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-2 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>
          <p className="text-sm text-muted">
            European electricity markets — live prices over WebSocket, generation mix from ENTSO-E.
          </p>
        </div>
        {live.lastUpdate && (
          <div className="text-xs text-muted">
            Last push: {new Date(live.lastUpdate).toLocaleTimeString()}
          </div>
        )}
      </header>

      {/* Top-level KPIs (cross-zone aggregates) */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiCard
          label="Active alerts"
          accent={prices?.alerts.total ? "warn" : "ok"}
          value={prices?.alerts.total ?? 0}
          hint="Across all zones"
        />
        <KpiCard
          label="PT − ES spread"
          accent={ptesSpread != null && Math.abs(ptesSpread) > 15 ? "danger" : "accent"}
          value={fmtEUR(ptesSpread)}
          hint="Iberian flagship pair"
        />
        <KpiCard
          label="Renewable share"
          accent="ok"
          value={fmtPct(renewKpi)}
          hint="Generation-weighted average"
        />
        <KpiCard
          label="CO₂ intensity"
          accent="warn"
          value={fmtGCO2(co2Kpi)}
          hint="Generation-weighted average"
        />
      </div>

      {/* Per-zone current-price strip */}
      <ZoneStrip latest={prices?.latest_per_zone ?? {}} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card title="European bidding zones" subtitle="7 highlighted markets" className="lg:col-span-1">
          <EuropeMap values={mapValues} height={340} />
        </Card>

        <Card
          title="Recent prices"
          subtitle="Hourly average · live"
          right={<LiveBadge state={live.state} />}
          className="lg:col-span-2"
        >
          {prices && prices.points.length > 0 ? (
            <PriceLine points={prices.points} height={340} />
          ) : (
            <LoadingCard label="Waiting for first price push…" />
          )}
        </Card>
      </div>

      <Card title="Generation mix — current hour" subtitle="One donut per bidding zone (when published by ENTSO-E)">
        {gen.isLoading ? (
          <LoadingCard />
        ) : gen.isError ? (
          <EmptyState title="Generation unavailable" body={String(gen.error)} />
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3">
            {ZONES.map((z) => (
              <div key={z.code} className="bg-panel/40 border border-edge rounded-lg p-2">
                <GenerationDonut points={gen.data?.by_category ?? []} zone={z.code} height={200} />
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card title="Renewable share — last 24 h" subtitle="% of generation that's clean">
        {gen.isLoading ? <LoadingCard /> : <RenewableShareLine points={gen.data?.renewable_share ?? []} height={280} />}
      </Card>

      <Card title="Recent anomaly alerts" subtitle="Latest 10 entries">
        <AlertsTable rows={recentAlerts as PricePoint[]} maxHeight={260} />
      </Card>
    </div>
  );
}

function weightedKpi(
  rows:
    | { zone: string; timestamp: string; total_mw: number; renewable_pct?: number | null; co2_g_per_kwh?: number | null }[]
    | undefined,
  field: "renewable_pct" | "co2_g_per_kwh",
): number | null {
  if (!rows || rows.length === 0) return null;
  const byZone: Record<string, typeof rows[number]> = {};
  for (const r of rows) {
    const prev = byZone[r.zone];
    if (!prev || r.timestamp > prev.timestamp) byZone[r.zone] = r;
  }
  const items = Object.values(byZone);
  const total = items.reduce((a, c) => a + (c.total_mw ?? 0), 0);
  if (total === 0) return null;
  const weighted = items.reduce((a, c) => {
    const v = (c as any)[field];
    return v == null ? a : a + v * c.total_mw;
  }, 0);
  return weighted / total;
}

function LiveBadge({ state }: { state: "connecting" | "open" | "closed" }) {
  const tone =
    state === "open" ? "text-ok" : state === "connecting" ? "text-warn" : "text-danger";
  const label =
    state === "open" ? "Live" : state === "connecting" ? "Connecting" : "Reconnecting";
  return (
    <span className={`text-xs ${tone}`}>
      <span className="inline-block h-1.5 w-1.5 rounded-full bg-current mr-1 align-middle" />
      {label}
    </span>
  );
}
