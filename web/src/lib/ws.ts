import { useEffect, useRef, useState } from "react";
import type { PricesResponse, WsMessage } from "./types";

type ConnState = "connecting" | "open" | "closed";

// Compute the WebSocket URL from the current page origin so it works both
// behind nginx in Docker (same origin) and in vite-dev (proxied).
function wsUrl(path: string) {
  if (typeof window === "undefined") return path;
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${window.location.host}${path}`;
}

interface PriceLive {
  state: ConnState;
  /** Last full price snapshot, merged from initial+updates. */
  data: PricesResponse | null;
  /** Latest server-pushed update timestamp (epoch ms). */
  lastUpdate: number | null;
}

export function usePriceWebSocket(): PriceLive {
  const [data, setData] = useState<PricesResponse | null>(null);
  const [state, setState] = useState<ConnState>("connecting");
  const [lastUpdate, setLastUpdate] = useState<number | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef(0);

  useEffect(() => {
    let cancelled = false;

    function connect() {
      if (cancelled) return;
      setState("connecting");
      const sock = new WebSocket(wsUrl("/ws/prices"));
      wsRef.current = sock;

      sock.onopen = () => {
        retryRef.current = 0;
        setState("open");
      };

      sock.onclose = () => {
        if (cancelled) return;
        setState("closed");
        const delay = Math.min(15_000, 500 * 2 ** retryRef.current);
        retryRef.current += 1;
        setTimeout(connect, delay);
      };

      sock.onerror = () => sock.close();

      sock.onmessage = (evt) => {
        let msg: WsMessage;
        try {
          msg = JSON.parse(evt.data);
        } catch {
          return;
        }
        if (msg.type === "price_update") {
          setData((prev) => {
            // Merge new_points into existing points, dedup by window_start+zone.
            const map = new Map<string, (typeof msg.new_points)[number]>();
            const seed = prev?.points ?? [];
            for (const p of seed) {
              map.set(`${p.zone_code}:${p.window_start}`, p);
            }
            for (const p of msg.new_points) {
              map.set(`${p.zone_code}:${p.window_start}`, p);
            }
            const merged = Array.from(map.values()).sort(
              (a, b) => +new Date(a.window_start) - +new Date(b.window_start),
            );
            return {
              points: merged,
              latest_per_zone: msg.latest_per_zone,
              alerts: msg.alerts,
              generated_at: new Date().toISOString(),
            };
          });
          setLastUpdate(Date.now());
        }
      };
    }

    connect();
    return () => {
      cancelled = true;
      wsRef.current?.close();
    };
  }, []);

  return { state, data, lastUpdate };
}
