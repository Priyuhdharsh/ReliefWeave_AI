import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client.js";

// Reads the RAGAS report and, while a run is in progress, polls until it finishes.
export function useRagas(enabled) {
  const [state, setState] = useState({ run: null, report: null, error: null, loading: enabled });
  const timer = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.ragas();
      setState({ run: data.run, report: data.report, error: null, loading: false });
      return data;
    } catch (error) {
      setState((s) => ({ ...s, error: error.message, loading: false }));
      return null;
    }
  }, []);

  useEffect(() => {
    if (enabled) refresh();
  }, [enabled, refresh]);

  useEffect(() => {
    clearTimeout(timer.current);
    if (state.run?.status === "running") timer.current = setTimeout(refresh, 5000);
    return () => clearTimeout(timer.current);
  }, [state, refresh]);

  const start = useCallback(async () => {
    try {
      await api.runRagas();
      await refresh();
    } catch (error) {
      setState((s) => ({ ...s, error: error.message }));
    }
  }, [refresh]);

  return { ...state, start, refresh };
}
