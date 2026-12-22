import { useEffect, useState } from "react";
import { fetchChennaiForecast } from "../lib/weather.js";

// Chennai outlook for the map. Nothing is fetched until `enabled` (the user asked about weather);
// then it refreshes every 30 minutes. A failure only shows "unavailable" on the card.
export function useForecast(enabled) {
  const [state, setState] = useState({ status: "loading", forecast: null });
  useEffect(() => {
    if (!enabled) return undefined;
    const controller = new AbortController();
    const load = () =>
      fetchChennaiForecast(controller.signal)
        .then((forecast) => setState({ status: "ok", forecast }))
        .catch((error) => error.name !== "AbortError" && setState((s) => (s.forecast ? s : { status: "error", forecast: null })));
    load();
    const timer = setInterval(load, 30 * 60 * 1000);
    return () => { controller.abort(); clearInterval(timer); };
  }, [enabled]);
  return state;
}
