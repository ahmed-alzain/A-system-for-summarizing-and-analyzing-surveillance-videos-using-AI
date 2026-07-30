"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getAccessToken } from "./auth-api";

export type NotificationEvent = {
  event: string;
  data: Record<string, unknown>;
  timestamp: string;
};

export type WSStatus = "connecting" | "connected" | "disconnected" | "error";

const RECONNECT_DELAY = 3000;
const PING_INTERVAL = 25000;

export function useNotifications() {
  const [status, setStatus] = useState<WSStatus>("disconnected");
  const [events, setEvents] = useState<NotificationEvent[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);
  const pingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const connect = useCallback(() => {
    const token = getAccessToken();
    if (!token) {
      setStatus("disconnected");
      return;
    }

    const baseUrl = process.env.NEXT_PUBLIC_WS_BASE_URL || process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";
    const wsUrl = baseUrl.replace(/^http/, "ws") + `/ws/notifications?token=${token}`;

    setStatus("connecting");
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setStatus("connected");
      // Start ping interval
      pingRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send("ping");
        }
      }, PING_INTERVAL);
    };

    ws.onmessage = (msg: MessageEvent) => {
      try {
        const data = JSON.parse(msg.data) as NotificationEvent;
        setEvents((prev) => [data, ...prev].slice(0, 100)); // keep last 100
        if (data.event !== "connected" && data.event !== "pong") {
          setUnreadCount((prev) => prev + 1);
        }
      } catch {
        // ignore
      }
    };

    ws.onerror = () => {
      setStatus("error");
    };

    ws.onclose = () => {
      setStatus("disconnected");
      if (pingRef.current) {
        clearInterval(pingRef.current);
        pingRef.current = null;
      }
      // Auto-reconnect
      reconnectRef.current = setTimeout(() => {
        connect();
      }, RECONNECT_DELAY);
    };
  }, []);

  const disconnect = useCallback(() => {
    if (reconnectRef.current) {
      clearTimeout(reconnectRef.current);
      reconnectRef.current = null;
    }
    if (pingRef.current) {
      clearInterval(pingRef.current);
      pingRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setStatus("disconnected");
  }, []);

  const markAllRead = useCallback(() => {
    setUnreadCount(0);
  }, []);

  const clearEvents = useCallback(() => {
    setEvents([]);
    setUnreadCount(0);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnect();
    };
  }, [disconnect]);

  return {
    status,
    events,
    unreadCount,
    connect,
    disconnect,
    markAllRead,
    clearEvents,
  };
}
