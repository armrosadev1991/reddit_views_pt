import type { ReactNode } from "react";

export function EmptyState({
  title,
  body,
  action,
}: {
  title: string;
  body?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="border border-dashed border-edge rounded-xl p-6 bg-panel/40 text-center">
      <h3 className="font-medium text-ink">{title}</h3>
      {body && <p className="text-sm text-muted mt-1">{body}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function LoadingCard({ label }: { label?: string }) {
  return (
    <div className="border border-edge rounded-xl p-6 bg-panel/40 text-center text-muted text-sm">
      <span className="inline-block animate-pulse">●</span> {label ?? "Loading…"}
    </div>
  );
}
