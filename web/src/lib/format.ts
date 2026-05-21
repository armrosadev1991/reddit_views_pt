import { format } from "date-fns";

export const fmtEUR = (v: number | null | undefined, decimals = 2) =>
  v == null || Number.isNaN(v) ? "—" : `€${v.toFixed(decimals)}`;

export const fmtMW = (v: number | null | undefined) =>
  v == null || Number.isNaN(v)
    ? "—"
    : `${v.toLocaleString("en-US", { maximumFractionDigits: 0 })} MW`;

export const fmtPct = (v: number | null | undefined, decimals = 1) =>
  v == null || Number.isNaN(v) ? "—" : `${v.toFixed(decimals)}%`;

export const fmtGCO2 = (v: number | null | undefined) =>
  v == null || Number.isNaN(v) ? "—" : `${Math.round(v)} g/kWh`;

export const fmtHour = (iso: string) => format(new Date(iso), "MMM d · HH:mm");

export const fmtShortHour = (iso: string) => format(new Date(iso), "HH:mm");

export const fmtDay = (iso: string) => format(new Date(iso), "MMM d");

export const numberOrDash = (v: number | null | undefined, decimals = 2) =>
  v == null || Number.isNaN(v) ? "—" : v.toFixed(decimals);
