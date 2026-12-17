import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { WS_URL } from "../api/client.js";

// One WebSocket connection for the whole website.
// The server sends: {event: "queue" | "doctor", doctor_id}
const LiveContext = createContext({ connected: false, subscribe: () => () => {} });

export function LiveProvider({ children }) {
  const [connected, setConnected] = useState(false);
  const listeners = useRef(new Set());

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let pingTimer = null;
    let retry = 0;
    let closed = false;

    function connect() {
      ws = new WebSocket(WS_URL);

      ws.onopen = () => {
        retry = 0;
        setConnected(true);
        // Ping every 25 seconds so the connection does not drop
        pingTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 25000);
      };

      ws.onmessage = (msg) => {
        if (msg.data === "pong") return;
        try {
          const event = JSON.parse(msg.data);
          listeners.current.forEach((fn) => fn(event));
        } catch {
          /* ghalat paigham, ignore */
        }
      };

      ws.onclose = () => {
        if (closed) return;
        setConnected(false);
        clearInterval(pingTimer);
        // Reconnect attempts: 1s, 2s, 4s ... up to 10s
        const delay = Math.min(1000 * 2 ** retry, 10000);
        retry += 1;
        reconnectTimer = setTimeout(connect, delay);
      };

      ws.onerror = () => ws.close();
    }

    connect();

    return () => {
      closed = true;
      clearTimeout(reconnectTimer);
      clearInterval(pingTimer);
      if (ws) {
        // If it is still connecting, let it finish, then close (to avoid a console error)
        if (ws.readyState === WebSocket.CONNECTING) ws.onopen = () => ws.close();
        else ws.close();
      }
    };
  }, []);

  const subscribe = useCallback((fn) => {
    listeners.current.add(fn);
    return () => listeners.current.delete(fn);
  }, []);

  const value = useMemo(() => ({ connected, subscribe }), [connected, subscribe]);
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}

export const useLive = () => useContext(LiveContext);

// For a component to listen to server messages
export function useLiveEvents(handler) {
  const { subscribe } = useLive();
  const ref = useRef(handler);
  ref.current = handler;
  useEffect(() => subscribe((event) => ref.current(event)), [subscribe]);
}
