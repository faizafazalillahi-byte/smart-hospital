import { useCallback, useEffect, useRef, useState } from "react";
import { useLive } from "../context/LiveContext.jsx";

const SAFETY_MS = 30000; // even while the WebSocket runs, check once every 30 seconds (safety net)

// Loads the data and keeps it fresh:
//  1. Reload immediately when a WebSocket message arrives (the real live update)
//  2. WebSocket band ho to har `intervalMs` baad polling (backup)
export function usePolling(fetcher, intervalMs = 5000, deps = []) {
  const { connected, subscribe } = useLive();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(null);

  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const seq = useRef(0); // an old response must not overwrite a newer one

  const reload = useCallback(async () => {
    const id = ++seq.current;
    try {
      const result = await fetcherRef.current();
      if (id !== seq.current) return null;
      setData(result);
      setError("");
      setUpdatedAt(new Date());
      return result;
    } catch (e) {
      if (id === seq.current) setError(e.message);
      return null;
    } finally {
      if (id === seq.current) setLoading(false);
    }
  }, []);

  // Load the first time (or when deps change)
  useEffect(() => {
    setLoading(true);
    setData(null);
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reload, ...deps]);

  // Backup polling (very rare while the WebSocket runs)
  const everyMs = connected ? SAFETY_MS : intervalMs;
  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden) reload();
    }, everyMs);
    return () => clearInterval(timer);
  }, [reload, everyMs]);

  // Reload as soon as a server message arrives (small debounce, so several messages cause one load)
  useEffect(() => {
    let timer = null;
    const off = subscribe(() => {
      clearTimeout(timer);
      timer = setTimeout(reload, 80);
    });
    return () => {
      off();
      clearTimeout(timer);
    };
  }, [subscribe, reload]);

  // When the connection returns, fetch what was missed
  useEffect(() => {
    if (connected) reload();
  }, [connected, reload]);

  return { data, error, loading, updatedAt, reload };
}
