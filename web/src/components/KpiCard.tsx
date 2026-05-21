import clsx from "clsx";
import type { ReactNode } from "react";

interface Props {
  label: string;
  value: ReactNode;
  delta?: ReactNode;
  accent?: "pt" | "es" | "accent" | "ok" | "warn" | "danger" | "muted";
  hint?: string;
}

const ACCENTS: Record<NonNullable<Props["accent"]>, string> = {
  pt: "text-pt",
  es: "text-es",
  accent: "text-accent",
  ok: "text-ok",
  warn: "text-warn",
  danger: "text-danger",
  muted: "text-muted",
};

export function KpiCard({ label, value, delta, accent = "accent", hint }: Props) {
  return (
    <div className="bg-panel/70 border border-edge rounded-xl px-4 py-4 shadow-card">
      <div className="flex items-center justify-between">
        <p className="text-[11px] uppercase tracking-wider text-muted">{label}</p>
        {delta != null && <span className="text-xs text-muted">{delta}</span>}
      </div>
      <div className={clsx("mt-1 font-semibold text-2xl tabular-nums", ACCENTS[accent])}>
        {value}
      </div>
      {hint && <p className="text-[11px] text-muted mt-1">{hint}</p>}
    </div>
  );
}
