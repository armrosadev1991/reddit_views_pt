import { ComposableMap, Geographies, Geography } from "react-simple-maps";
import { ZONE_COLORS } from "../lib/colors";

const TOPO_URL =
  "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";

interface Props {
  ptValue?: string;
  esValue?: string;
  height?: number;
}

export function IberiaMap({ ptValue, esValue, height = 300 }: Props) {
  return (
    <div className="relative" style={{ height }}>
      <ComposableMap
        projection="geoMercator"
        projectionConfig={{ scale: 2200, center: [-4, 40] }}
        width={760}
        height={height}
        style={{ width: "100%", height: "100%" }}
      >
        <Geographies geography={TOPO_URL}>
          {({ geographies }) =>
            geographies.map((geo) => {
              const id = String(geo.id);
              const isPT = id === "620";
              const isES = id === "724";
              const fill = isPT
                ? ZONE_COLORS.PT
                : isES
                ? ZONE_COLORS.ES
                : "#1d2941";
              return (
                <Geography
                  key={geo.rsmKey}
                  geography={geo}
                  fill={fill}
                  stroke={isPT || isES ? "#0b0f17" : "#101828"}
                  strokeWidth={isPT || isES ? 0.8 : 0.4}
                  style={{
                    default: { outline: "none", opacity: isPT || isES ? 1 : 0.5 },
                    hover: { outline: "none", filter: "brightness(1.1)" },
                    pressed: { outline: "none" },
                  }}
                />
              );
            })
          }
        </Geographies>
      </ComposableMap>

      <div className="pointer-events-none absolute inset-0 flex flex-col justify-between p-3 text-xs">
        <div className="flex justify-between">
          <Pill label="PT" value={ptValue} color={ZONE_COLORS.PT} />
          <Pill label="ES" value={esValue} color={ZONE_COLORS.ES} />
        </div>
        <p className="text-[10px] text-muted text-center">
          Iberian Peninsula · day-ahead bidding zones
        </p>
      </div>
    </div>
  );
}

function Pill({ label, value, color }: { label: string; value?: string; color: string }) {
  return (
    <div
      className="rounded-md px-2 py-1 bg-panel/80 border border-edge backdrop-blur"
      style={{ boxShadow: `inset 0 0 0 1px ${color}` }}
    >
      <span className="text-muted">{label} </span>
      <span className="font-semibold text-ink">{value ?? "—"}</span>
    </div>
  );
}
