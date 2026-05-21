import { ZONES, colorForZone } from "../lib/zones";

interface Props {
  selected: Set<string>;
  onChange: (next: Set<string>) => void;
  showAllButton?: boolean;
}

/** Multi-select pills for filtering charts to a subset of zones. */
export function ZoneFilter({ selected, onChange, showAllButton = true }: Props) {
  const allOn = selected.size === ZONES.length;

  function toggle(code: string) {
    const next = new Set(selected);
    if (next.has(code)) next.delete(code);
    else next.add(code);
    onChange(next);
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs">
      {showAllButton && (
        <button
          onClick={() => onChange(allOn ? new Set() : new Set(ZONES.map((z) => z.code)))}
          className="px-2.5 py-1 rounded border border-edge text-muted hover:text-ink"
        >
          {allOn ? "Clear" : "All"}
        </button>
      )}
      {ZONES.map((z) => {
        const on = selected.has(z.code);
        return (
          <button
            key={z.code}
            onClick={() => toggle(z.code)}
            className={`px-2.5 py-1 rounded border transition-colors ${
              on
                ? "bg-panel2 text-ink"
                : "border-edge text-muted hover:text-ink"
            }`}
            style={{
              borderColor: on ? colorForZone(z.code) : undefined,
              boxShadow: on ? `inset 0 0 0 1px ${colorForZone(z.code)}` : undefined,
            }}
          >
            {z.code}
          </button>
        );
      })}
    </div>
  );
}
