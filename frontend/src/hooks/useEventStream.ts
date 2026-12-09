import { useEffect, useState } from "react";
import type { QueryLogItem } from "@/api/schema";

export function useEventStream(enabled = true) {
  const [events, setEvents] = useState<QueryLogItem[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (!enabled || typeof EventSource === "undefined") return;

    let es: EventSource | null = null;
    let retryTimer: number | null = null;
    let closed = false;

    const connect = () => {
      if (closed) return;
      es = new EventSource("/api/stream");
      es.onopen = () => setConnected(true);
      es.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data) as QueryLogItem;
          setEvents((prev) => [parsed, ...prev].slice(0, 50));
        } catch {
          // ignore malformed keepalive
        }
      };
      es.onerror = () => {
        setConnected(false);
        es?.close();
        if (!closed) {
          retryTimer = window.setTimeout(connect, 3000);
        }
      };
    };

    connect();
    return () => {
      closed = true;
      es?.close();
      if (retryTimer !== null) window.clearTimeout(retryTimer);
    };
  }, [enabled]);

  return { events, connected };
}
