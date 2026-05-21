import { fmtEUR, fmtHour, numberOrDash } from "../lib/format";
import type { PricePoint } from "../lib/types";
import { colorForZone, displayForZone } from "../lib/zones";

interface Props {
  rows: PricePoint[];
  emptyLabel?: string;
  maxHeight?: number;
}

const ALERT_STYLES: Record<string, string> = {
  PRICE_SPIKE: "bg-warn/15 text-warn border border-warn/30",
  SPREAD_ALERT: "bg-danger/15 text-danger border border-danger/30",
};

export function AlertsTable({ rows, emptyLabel = "No anomalies", maxHeight = 360 }: Props) {
  if (rows.length === 0) {
    return (
      <div className="border border-edge bg-panel/40 rounded-lg p-6 text-center text-sm text-muted">
        ✅ {emptyLabel}
      </div>
    );
  }
  return (
    <div className="overflow-auto border border-edge rounded-lg" style={{ maxHeight }}>
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-panel/95 backdrop-blur text-xs uppercase text-muted">
          <tr>
            <th className="text-left px-3 py-2 font-medium">Hour</th>
            <th className="text-left px-3 py-2 font-medium">Zone</th>
            <th className="text-right px-3 py-2 font-medium">Price</th>
            <th className="text-right px-3 py-2 font-medium">Z-score</th>
            <th className="text-right px-3 py-2 font-medium">Spread</th>
            <th className="text-left px-3 py-2 font-medium">Alert</th>
          </tr>
        </thead>
        <tbody className="text-ink">
          {rows.map((r, i) => (
            <tr
              key={`${r.zone_code}-${r.window_start}-${i}`}
              className="border-t border-edge/60 hover:bg-panel2"
            >
              <td className="px-3 py-2 whitespace-nowrap tabular-nums">{fmtHour(r.window_start)}</td>
              <td className="px-3 py-2">
                <span
                  className="rounded px-2 py-0.5 text-xs font-semibold"
                  title={displayForZone(r.zone_code)}
                  style={{
                    color: colorForZone(r.zone_code),
                    backgroundColor: colorForZone(r.zone_code) + "22",
                  }}
                >
                  {r.zone_code}
                </span>
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{fmtEUR(r.avg_price_eur_mwh)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{numberOrDash(r.price_zscore, 2)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{numberOrDash(r.pt_es_spread, 2)}</td>
              <td className="px-3 py-2">
                {r.alert_type !== "NONE" && (
                  <span
                    className={`text-xs px-2 py-0.5 rounded ${ALERT_STYLES[r.alert_type] ?? "bg-panel2 border border-edge"}`}
                  >
                    {r.alert_type}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
