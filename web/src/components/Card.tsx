import { type PropsWithChildren, type ReactNode } from "react";
import clsx from "clsx";

interface CardProps {
  title?: ReactNode;
  subtitle?: ReactNode;
  right?: ReactNode;
  className?: string;
  padded?: boolean;
}

export function Card({
  title,
  subtitle,
  right,
  className,
  padded = true,
  children,
}: PropsWithChildren<CardProps>) {
  return (
    <section
      className={clsx(
        "bg-panel/60 border border-edge rounded-xl shadow-card backdrop-blur",
        className,
      )}
    >
      {(title || right) && (
        <header className="flex items-start justify-between gap-2 px-5 pt-4 pb-2">
          <div>
            {title && <h2 className="text-sm font-semibold text-ink">{title}</h2>}
            {subtitle && (
              <p className="text-xs text-muted mt-0.5">{subtitle}</p>
            )}
          </div>
          {right && <div className="text-xs text-muted">{right}</div>}
        </header>
      )}
      <div className={clsx(padded && "px-5 pb-5 pt-1")}>{children}</div>
    </section>
  );
}
