// Re-export zone colors from the central registry so existing imports keep working.
export { ZONE_COLORS, colorForZone } from "./zones";

export const CATEGORY_COLORS: Record<string, string> = {
  solar: "#f1c40f",
  wind: "#3498db",
  hydro: "#1abc9c",
  nuclear: "#9b59b6",
  fossil_gas: "#e67e22",
  fossil_coal: "#34495e",
  fossil_oil: "#7f8c8d",
  biomass: "#27ae60",
  geothermal: "#c0392b",
  marine: "#16a085",
  other_renewable: "#2ecc71",
  waste: "#95a5a6",
  other: "#bdc3c7",
};

export const CATEGORY_ORDER = [
  "nuclear", "hydro", "wind", "solar", "biomass", "geothermal", "marine",
  "other_renewable", "fossil_gas", "fossil_coal", "fossil_oil", "waste", "other",
];

export const CATEGORY_LABELS: Record<string, string> = {
  solar: "Solar",
  wind: "Wind",
  hydro: "Hydro",
  nuclear: "Nuclear",
  fossil_gas: "Gas",
  fossil_coal: "Coal / Lignite",
  fossil_oil: "Oil",
  biomass: "Biomass",
  geothermal: "Geothermal",
  marine: "Marine",
  other_renewable: "Other Renewable",
  waste: "Waste",
  other: "Other",
};

export const RENEWABLE_CATEGORIES = new Set([
  "biomass", "hydro", "marine", "other_renewable",
  "solar", "wind", "geothermal",
]);

export const colorForCategory = (cat: string) =>
  CATEGORY_COLORS[cat] ?? "#888";

export const labelForCategory = (cat: string) =>
  CATEGORY_LABELS[cat] ?? cat;
