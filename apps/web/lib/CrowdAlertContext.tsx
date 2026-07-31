"use client";

import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

export type CrowdAlert = {
  id: string;
  count: number;
  threshold: number;
  maxCount: number;
  uniqueCount: number;
  timestamp: Date;
  source: string;
};

type CrowdAlertContextType = {
  alerts: CrowdAlert[];
  unreadAlerts: CrowdAlert[];
  addAlert: (alert: Omit<CrowdAlert, "id" | "timestamp">) => void;
  removeAlert: (id: string) => void;
  removeActiveAlertByThreshold: (threshold: number, source: string) => void;
  clearAll: () => void;
  markAllRead: () => void;
};

const CrowdAlertContext = createContext<CrowdAlertContextType | undefined>(undefined);

export function CrowdAlertProvider({ children }: { children: ReactNode }) {
  const [alerts, setAlerts] = useState<CrowdAlert[]>([]);
  const readIdsRef = useRef(new Set<string>());
  const [readVersion, setReadVersion] = useState(0);

  const addAlert = useCallback((alert: Omit<CrowdAlert, "id" | "timestamp">) => {
    setAlerts((prev) => {
      const lastUnread = prev.find((a) => !readIdsRef.current.has(a.id));
      if (lastUnread && lastUnread.threshold === alert.threshold && lastUnread.source === alert.source) {
        return prev;
      }
      const newAlert: CrowdAlert = {
        ...alert,
        id: `crowd-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        timestamp: new Date(),
      };
      return [newAlert, ...prev].slice(0, 50);
    });
  }, []);

  const removeAlert = useCallback((id: string) => {
    setAlerts((prev) => prev.filter((a) => a.id !== id));
    readIdsRef.current.delete(id);
  }, []);

  const removeActiveAlertByThreshold = useCallback((threshold: number, source: string) => {
    setAlerts((prev) => prev.filter((a) => !(a.threshold === threshold && a.source === source && !readIdsRef.current.has(a.id))));
  }, []);

  const clearAll = useCallback(() => {
    setAlerts([]);
    readIdsRef.current = new Set();
  }, []);

  const markAllRead = useCallback(() => {
    alerts.forEach((a) => readIdsRef.current.add(a.id));
    setReadVersion((v) => v + 1);
  }, [alerts]);

  const unreadAlerts = useMemo(
    () => alerts.filter((a) => !readIdsRef.current.has(a.id)),
    [alerts, readVersion],
  );

  const value = useMemo(
    () => ({ alerts, unreadAlerts, addAlert, removeAlert, removeActiveAlertByThreshold, clearAll, markAllRead }),
    [alerts, unreadAlerts, addAlert, removeAlert, removeActiveAlertByThreshold, clearAll, markAllRead],
  );

  return (
    <CrowdAlertContext.Provider value={value}>
      {children}
    </CrowdAlertContext.Provider>
  );
}

export function useCrowdAlerts() {
  const ctx = useContext(CrowdAlertContext);
  if (!ctx) throw new Error("useCrowdAlerts must be used within CrowdAlertProvider");
  return ctx;
}
