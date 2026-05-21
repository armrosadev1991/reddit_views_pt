import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export function useGeneration(hoursBack: number) {
  return useQuery({
    queryKey: ["generation", hoursBack],
    queryFn: () => api.generation({ hoursBack }),
    staleTime: 5 * 60 * 1000,
    refetchInterval: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
  });
}

/** Fallback HTTP poll for prices when the WebSocket can't connect. */
export function usePricesPolling(enabled: boolean) {
  return useQuery({
    queryKey: ["prices-fallback"],
    queryFn: () => api.prices({}),
    enabled,
    refetchInterval: 30_000,
    refetchOnWindowFocus: false,
  });
}
