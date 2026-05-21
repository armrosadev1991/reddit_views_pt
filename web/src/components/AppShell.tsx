import { NavLink } from "react-router-dom";
import { Activity, Zap, Battery, Menu, Radio } from "lucide-react";
import { useEffect, useState, type PropsWithChildren } from "react";
import { usePriceWebSocket } from "../lib/ws";
import { PriceLiveContext } from "../lib/live-context";

const NAV = [
  { to: "/", label: "Overview", icon: Activity, end: true },
  { to: "/prices", label: "Prices", icon: Zap, end: false },
  { to: "/generation", label: "Generation Mix", icon: Battery, end: false },
];

export default function AppShell({ children }: PropsWithChildren) {
  const live = usePriceWebSocket();
  const [open, setOpen] = useState(false);

  // Close mobile drawer on route change (best-effort)
  useEffect(() => {
    const close = () => setOpen(false);
    window.addEventListener("popstate", close);
    return () => window.removeEventListener("popstate", close);
  }, []);

  return (
    <PriceLiveContext.Provider value={live}>
      <div className="min-h-full flex flex-col lg:flex-row">
        {/* Mobile header */}
        <header className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-edge bg-panel/80 backdrop-blur">
          <div className="flex items-center gap-2 font-semibold">
            <span className="text-accent">⚡</span> Energy Monitor
          </div>
          <button
            className="p-2 rounded hover:bg-panel2"
            onClick={() => setOpen((v) => !v)}
            aria-label="Toggle nav"
          >
            <Menu size={18} />
          </button>
        </header>

        {/* Sidebar */}
        <aside
          className={[
            "lg:w-64 lg:shrink-0 lg:border-r lg:border-edge lg:bg-panel/60 lg:backdrop-blur lg:sticky lg:top-0 lg:h-screen lg:block",
            open ? "block" : "hidden",
            "border-b border-edge bg-panel/80",
          ].join(" ")}
        >
          <div className="hidden lg:flex items-center gap-2 px-5 pt-6 pb-4 text-lg font-semibold">
            <span className="text-accent">⚡</span> Energy Monitor
          </div>
          <nav className="px-2 py-2 lg:py-0 flex flex-col gap-1">
            {NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  [
                    "flex items-center gap-3 px-3 py-2 rounded text-sm transition-colors",
                    isActive
                      ? "bg-accent/15 text-ink"
                      : "text-muted hover:text-ink hover:bg-panel2",
                  ].join(" ")
                }
              >
                <Icon size={16} />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="hidden lg:block mt-auto px-4 pb-6 pt-10 text-xs text-muted space-y-2">
            <ConnIndicator state={live.state} />
            <div className="text-[11px] leading-relaxed">
              Prices stream over WebSocket from the Gold Delta layer.<br />
              Generation pulled live from ENTSO-E.
            </div>
          </div>
        </aside>

        {/* Main */}
        <main className="flex-1 min-w-0">
          <div className="mx-auto max-w-[1500px] px-4 sm:px-6 lg:px-8 py-6 lg:py-8">
            {children}
          </div>
        </main>
      </div>
    </PriceLiveContext.Provider>
  );
}

function ConnIndicator({ state }: { state: "connecting" | "open" | "closed" }) {
  const color =
    state === "open" ? "bg-ok" : state === "connecting" ? "bg-warn" : "bg-danger";
  const label =
    state === "open" ? "Live" : state === "connecting" ? "Connecting…" : "Reconnecting…";
  return (
    <div className="flex items-center gap-2">
      <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${color}`}>
        {state === "open" && (
          <span className="absolute inline-flex h-full w-full rounded-full bg-ok opacity-60 animate-ping" />
        )}
      </span>
      <Radio size={12} className="text-muted" />
      <span className="text-muted">{label}</span>
    </div>
  );
}
