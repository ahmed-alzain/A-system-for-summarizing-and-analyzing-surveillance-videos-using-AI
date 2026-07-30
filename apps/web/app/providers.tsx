"use client";

import { ToastProvider } from "@/components/Toast";
import { ThemeProvider } from "@/lib/ThemeProvider";
import { AuthProvider } from "@/lib/AuthContext";
import { ModelProvider } from "@/lib/ModelContext";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <ModelProvider><ToastProvider>{children}</ToastProvider></ModelProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}
