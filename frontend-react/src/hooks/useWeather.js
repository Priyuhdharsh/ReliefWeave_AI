import { useEffect, useState } from "react";
import { fetchChennaiWeather } from "../lib/weather.js";

export function useWeather() {
  const [state, setState] = useState({ status: "loading", weather: null });
  useEffect(() => {
    const controller = new AbortController();
    fetchChennaiWeather(controller.signal)
      .then((weather) => setState({ status: "ok", weather }))
      .catch((error) => error.name !== "AbortError" && setState({ status: "error", weather: null }));
    return () => controller.abort();
  }, []);
  return state;
}
