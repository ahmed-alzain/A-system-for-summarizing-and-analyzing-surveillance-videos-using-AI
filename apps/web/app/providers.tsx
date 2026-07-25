"use client";

import { ToastProvider } from "@/components/Toast";
import { ThemeProvider } from "@/lib/ThemeProvider";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <ToastProvider>{children}</ToastProvider>
    </ThemeProvider>
  );
}
