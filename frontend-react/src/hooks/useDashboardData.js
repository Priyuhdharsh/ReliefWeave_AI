import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client.js";

const SOURCES = {
  incidents: () => api.list("/incidents"),
  resources: () => api.list("/resources"),
  hospitals: () => api.list("/hospitals"),
  shelters: () => api.list("/shelters"),
  summary: () => api.hospitalSummary(),
};

const REFRESH_MS = 60000;

// Loads every register independently, so one failing endpoint does not blank the page.
export function useDashboardData() {
  const [data, setData] = useState({ incidents: [], resources: [], hospitals: [], shelters: [], summary: {} });
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    const names = Object.keys(SOURCES);
    const settled = await Promise.allSettled(names.map((name) => SOURCES[name]()));
    const next = {};
    const failed = {};
    settled.forEach((result, index) => {
      if (result.status === "fulfilled") next[names[index]] = result.value ?? (names[index] === "summary" ? {} : []);
      else failed[names[index]] = result.reason?.message || "Failed to load";
    });
    setData((previous) => ({ ...previous, ...next }));
    setErrors(failed);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  return { ...data, errors, loading, reload: load };
}
