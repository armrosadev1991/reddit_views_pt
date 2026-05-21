import { ZONES, colorForZone, displayForZone } from "../lib/zones";
import { fmtEUR } from "../lib/format";
import type { PricePoint } from "../lib/types";

interface Props {
  latest: Record<string, PricePoint | undefined>;
}

/** A compact strip of one card per configured zone — scales to N zones. */
export function ZoneStrip({ latest }: Props) {
  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-7 gap-3">
      {ZONES.map((z) => {
        const row = latest[z.code];
        const price = row?.avg_price_eur_mwh;
        const spike = row?.is_price_spike;
        return (
          <div
            key={z.code}
            className="bg-panel/70 border border-edge rounded-xl px-3 py-3 shadow-card"
            style={{ borderLeft: `3px solid ${colorForZone(z.code)}` }}
          >
            <div className="flex items-baseline justify-between">
              <span className="text-[11px] text-muted">{z.code}</span>
              <span
                className="text-[10px] uppercase tracking-wider"
                style={{ color: colorForZone(z.code) }}
              >
                {spike ? "spike" : "live"}
              </span>
            </div>
            <div className="font-semibold text-lg tabular-nums leading-tight mt-0.5">
              {fmtEUR(price)}
            </div>
            <div className="text-[10px] text-muted truncate">
              {displayForZone(z.code)}
            </div>
          </div>
        );
      })}
    </div>
  );
}
