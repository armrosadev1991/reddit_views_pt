import { ComposableMap, Geographies, Geography } from "react-simple-maps";
import { COUNTRY_ID_TO_ZONE, ZONES, colorForZone } from "../lib/zones";

const TOPO_URL =
  "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";

interface Props {
  /** Optional per-zone label to overlay (e.g. price). */
  values?: Record<string, string | undefined>;
  height?: number;
}

export function EuropeMap({ values = {}, height = 380 }: Props) {
  return (
    <div className="relative" style={{ height }}>
      <ComposableMap
        projection="geoMercator"
        projectionConfig={{ scale: 700, center: [9, 50] }}
        width={760}
        height={height}
        style={{ width: "100%", height: "100%" }}
      >
        <Geographies geography={TOPO_URL}>
          {({ geographies }) =>
            geographies.map((geo) => {
              const id = String(geo.id).padStart(3, "0");
              const zone = COUNTRY_ID_TO_ZONE[id];
              const isHighlighted = !!zone;
              const fill = isHighlighted ? colorForZone(zone) : "#1d2941";
              return (
                <Geography
                  key={geo.rsmKey}
                  geography={geo}
                  fill={fill}
                  stroke={isHighlighted ? "#0b0f17" : "#101828"}
                  strokeWidth={isHighlighted ? 0.6 : 0.3}
                  style={{
                    default: { outline: "none", opacity: isHighlighted ? 1 : 0.45 },
                    hover: { outline: "none", filter: "brightness(1.15)" },
                    pressed: { outline: "none" },
                  }}
                />
              );
            })
          }
        </Geographies>
      </ComposableMap>

      <div className="pointer-events-none absolute inset-0 p-3 flex flex-col">
        <div className="flex flex-wrap gap-1.5 max-w-[60%]">
          {ZONES.map((z) => (
            <span
              key={z.code}
              className="rounded-md px-2 py-0.5 text-[10px] bg-panel/90 border border-edge backdrop-blur"
              style={{ boxShadow: `inset 0 0 0 1px ${z.color}` }}
            >
              <span className="text-muted">{z.code} </span>
              <span className="font-semibold text-ink">{values[z.code] ?? "—"}</span>
            </span>
          ))}
        </div>
        <p className="text-[10px] text-muted text-center mt-auto">
          7 European bidding zones · IT-N highlights all of Italy
        </p>
      </div>
    </div>
  );
}
