import { useCallback, useEffect, useRef, useState } from "react";
import { useLive } from "../context/LiveContext.jsx";

const SAFETY_MS = 30000; // WebSocket chal raha ho tab bhi har 30 second me ek baar check (safety net)

// Data load karta hai aur usay taaza rakhta hai:
//  1. WebSocket se paigham aate hi turant dobara load (asal live update)
//  2. WebSocket band ho to har `intervalMs` baad polling (backup)
export function usePolling(fetcher, intervalMs = 5000, deps = []) {
  const { connected, subscribe } = useLive();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(null);

  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const seq = useRef(0); // purana jawab naye ko overwrite na kare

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

  // Pehli baar (ya deps badalne par) load
  useEffect(() => {
    setLoading(true);
    setData(null);
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reload, ...deps]);

  // Backup polling (WebSocket chal raha ho to bohat kam)
  const everyMs = connected ? SAFETY_MS : intervalMs;
  useEffect(() => {
    const timer = setInterval(() => {
      if (!document.hidden) reload();
    }, everyMs);
    return () => clearInterval(timer);
  }, [reload, everyMs]);

  // Server ka paigham aate hi reload (thora sa debounce, taake ek saath kai paigham aayen to ek hi baar load ho)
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

  // Connection wapas aaye to jo kuch miss hua wo le aayein
  useEffect(() => {
    if (connected) reload();
  }, [connected, reload]);

  return { data, error, loading, updatedAt, reload };
}
