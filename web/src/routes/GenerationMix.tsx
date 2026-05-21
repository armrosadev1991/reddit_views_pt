import { useMemo, useState } from "react";
import { Card } from "../components/Card";
import { KpiCard } from "../components/KpiCard";
import { LoadingCard, EmptyState } from "../components/EmptyState";
import { GenerationDonut } from "../components/charts/GenerationDonut";
import { GenerationStackedArea } from "../components/charts/GenerationStackedArea";
import { RenewableShareLine } from "../components/charts/RenewableShareLine";
import { Co2IntensityLine } from "../components/charts/Co2IntensityLine";
import { TopSourcesBars } from "../components/charts/TopSourcesBars";
import { useGeneration } from "../lib/hooks";
import { fmtGCO2, fmtMW, fmtPct } from "../lib/format";
import { ZONES, colorForZone } from "../lib/zones";

const HOURS_OPTIONS = [12, 24, 48, 72, 168];

export default function GenerationMix() {
  const [hours, setHours] = useState(48);
  const [focusZone, setFocusZone] = useState<string>("PT");
  const gen = useGeneration(hours);

  const latestByZone = useMemo(() => {
    const out: Record<string, { total_mw: number; renewable_pct: number | null; co2: number | null }> = {};
    if (!gen.data) return out;
    for (const z of ZONES) {
      const r = gen.data.renewable_share
        .filter((p) => p.zone === z.code)
        .sort((a, b) => +new Date(b.timestamp) - +new Date(a.timestamp))[0];
      const c = gen.data.co2_intensity
        .filter((p) => p.zone === z.code)
        .sort((a, b) => +new Date(b.timestamp) - +new Date(a.timestamp))[0];
      if (r) {
        out[z.code] = {
          total_mw: r.total_mw,
          renewable_pct: r.renewable_pct,
          co2: c?.co2_g_per_kwh ?? null,
        };
      }
    }
    return out;
  }, [gen.data]);

  // Iberia-wide & Europe-wide weighted aggregates
  const europe = useMemo(() => {
    const items = Object.values(latestByZone);
    if (items.length === 0) return null;
    const total = items.reduce((a, c) => a + c.total_mw, 0);
    if (total === 0) return null;
    const renew =
      items.reduce((a, c) => (c.renewable_pct == null ? a : a + c.renewable_pct * c.total_mw), 0) / total;
    const co2 =
      items.reduce((a, c) => (c.co2 == null ? a : a + c.co2 * c.total_mw), 0) / total;
    return { total_mw: total, renewable_pct: renew, co2 };
  }, [latestByZone]);

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Generation Mix</h1>
          <p className="text-sm text-muted">
            Live electricity generation by source from the ENTSO-E Transparency Platform — {ZONES.length} zones.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          {HOURS_OPTIONS.map((h) => (
            <button
              key={h}
              onClick={() => setHours(h)}
              className={`px-3 py-1.5 rounded border ${
                hours === h
                  ? "bg-accent/15 text-ink border-accent/40"
                  : "border-edge text-muted hover:text-ink"
              }`}
            >
              {h <= 24 ? `${h} h` : `${Math.round(h / 24)} d`}
            </button>
          ))}
        </div>
      </header>

      {gen.isError && (
        <EmptyState
          title="Couldn't load generation data"
          body={String((gen.error as Error)?.message ?? gen.error)}
        />
      )}

      {/* Europe-wide KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <KpiCard label="Total generation (7 zones)" value={fmtMW(europe?.total_mw ?? null)} />
        <KpiCard label="Renewable share (avg)" accent="ok" value={fmtPct(europe?.renewable_pct ?? null)} />
        <KpiCard label="CO₂ intensity (avg)" accent="warn" value={fmtGCO2(europe?.co2 ?? null)} />
      </div>

      {/* Per-zone snapshot table */}
      <Card title="Per-zone snapshot" subtitle="Latest published hour, by zone">
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
          {ZONES.map((z) => {
            const s = latestByZone[z.code];
            return (
              <div
                key={z.code}
                className="bg-panel/40 border border-edge rounded-lg p-3"
                style={{ borderTop: `3px solid ${colorForZone(z.code)}` }}
              >
                <div className="flex items-baseline justify-between">
                  <span className="text-xs font-semibold">{z.code}</span>
                  <span className="text-[10px] text-muted">{z.display}</span>
                </div>
                <div className="mt-1 text-base font-semibold tabular-nums">
                  {fmtMW(s?.total_mw ?? null)}
                </div>
                <div className="text-[11px] text-muted">
                  <span className="text-ok">{fmtPct(s?.renewable_pct ?? null)}</span>
                  <span className="mx-1">·</span>
                  <span className="text-warn">{fmtGCO2(s?.co2 ?? null)}</span>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Donuts grid */}
      <Card title="Generation mix per zone" subtitle="Current hour — share by category">
        {gen.isLoading ? (
          <LoadingCard />
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-3">
            {ZONES.map((z) => (
              <div key={z.code} className="bg-panel/40 border border-edge rounded-lg p-2">
                <GenerationDonut points={gen.data?.by_category ?? []} zone={z.code} height={210} />
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Multi-zone time-series */}
      <Card title="Renewable share — over time" subtitle="% of generation that's clean, all zones">
        {gen.isLoading ? <LoadingCard /> : <RenewableShareLine points={gen.data?.renewable_share ?? []} height={300} />}
      </Card>

      <Card title="CO₂ operational intensity" subtitle="gCO₂/kWh weighted by mix, all zones">
        {gen.isLoading ? <LoadingCard /> : <Co2IntensityLine points={gen.data?.co2_intensity ?? []} height={300} />}
      </Card>

      {/* Zone deep-dive */}
      <Card
        title="Zone deep-dive"
        subtitle="Stacked area + sources for one zone at a time"
        right={
          <div className="flex flex-wrap gap-1">
            {ZONES.map((z) => (
              <button
                key={z.code}
                onClick={() => setFocusZone(z.code)}
                className={`px-2 py-1 rounded border text-[11px] ${
                  focusZone === z.code
                    ? "text-ink"
                    : "border-edge text-muted hover:text-ink"
                }`}
                style={{
                  borderColor: focusZone === z.code ? colorForZone(z.code) : undefined,
                  boxShadow: focusZone === z.code ? `inset 0 0 0 1px ${colorForZone(z.code)}` : undefined,
                }}
              >
                {z.code}
              </button>
            ))}
          </div>
        }
      >
        {gen.isLoading ? (
          <LoadingCard />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div>
              <h3 className="text-xs text-muted mb-1">Sources right now</h3>
              <TopSourcesBars points={gen.data?.raw ?? []} zone={focusZone} height={340} />
            </div>
            <div>
              <h3 className="text-xs text-muted mb-1">Generation over time</h3>
              <GenerationStackedArea points={gen.data?.by_category ?? []} zone={focusZone} height={340} />
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
