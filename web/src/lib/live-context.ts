import { createContext, useContext } from "react";
import type { PricesResponse } from "./types";

export interface PriceLive {
  state: "connecting" | "open" | "closed";
  data: PricesResponse | null;
  lastUpdate: number | null;
}

export const PriceLiveContext = createContext<PriceLive>({
  state: "connecting",
  data: null,
  lastUpdate: null,
});

export const usePriceLive = () => useContext(PriceLiveContext);
