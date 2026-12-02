import { useCallback, useEffect, useRef, useState } from "react";
import type { StreamEvent } from "../types";

export type SocketState = "connecting" | "open" | "closed";

/** Native WebSocket to /ws/recommend with simple exponential reconnect. */
export function useRecommendSocket(onEvent: (e: StreamEvent) => void) {
  const [state, setState] = useState<SocketState>("connecting");
  const ws = useRef<WebSocket | null>(null);
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    let retry = 0;
    let timer: number | undefined;
    let disposed = false;

    const connect = () => {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const sock = new WebSocket(`${proto}://${location.host}/ws/recommend`);
      ws.current = sock;
      setState("connecting");
      sock.onopen = () => {
        retry = 0;
        setState("open");
      };
      sock.onmessage = (m) => {
        try {
          handler.current(JSON.parse(m.data) as StreamEvent);
        } catch {
          /* ignore malformed frames */
        }
      };
      sock.onclose = () => {
        setState("closed");
        if (!disposed) timer = window.setTimeout(connect, Math.min(8000, 500 * 2 ** retry++));
      };
    };
    connect();
    return () => {
      disposed = true;
      window.clearTimeout(timer);
      ws.current?.close();
    };
  }, []);

  const send = useCallback((prompt: string, count = 3) => {
    if (ws.current?.readyState !== WebSocket.OPEN) return false;
    ws.current.send(JSON.stringify({ prompt, count }));
    return true;
  }, []);

  return { state, send };
}
