// Central zone registry for the frontend.
// Mirrors src/zones.py — keep in sync if you add/remove zones.

export interface ZoneDef {
  code: string;
  display: string;
  color: string;
  /** ISO numeric, used by the world-atlas TopoJSON country IDs. */
  countryId: string;
}

export const ZONES: ZoneDef[] = [
  { code: "PT",    display: "Portugal",            color: "#1abc9c", countryId: "620" },
  { code: "ES",    display: "Spain",               color: "#e74c3c", countryId: "724" },
  { code: "FR",    display: "France",              color: "#3aa0ff", countryId: "250" },
  { code: "DE_LU", display: "Germany–Luxembourg",  color: "#f39c12", countryId: "276" },
  { code: "IT_N",  display: "Italy (North)",       color: "#f1c40f", countryId: "380" },
  { code: "NL",    display: "Netherlands",         color: "#9b59b6", countryId: "528" },
  { code: "BE",    display: "Belgium",             color: "#e84393", countryId: "056" },
];

export const ZONE_CODES = ZONES.map((z) => z.code);

export const ZONE_BY_CODE: Record<string, ZoneDef> = Object.fromEntries(
  ZONES.map((z) => [z.code, z]),
);

export const ZONE_COLORS: Record<string, string> = Object.fromEntries(
  ZONES.map((z) => [z.code, z.color]),
);

export const COUNTRY_ID_TO_ZONE: Record<string, string> = Object.fromEntries(
  ZONES.map((z) => [z.countryId, z.code]),
);

export const colorForZone = (code: string) =>
  ZONE_COLORS[code] ?? "#7b8aa6";

export const displayForZone = (code: string) =>
  ZONE_BY_CODE[code]?.display ?? code;
