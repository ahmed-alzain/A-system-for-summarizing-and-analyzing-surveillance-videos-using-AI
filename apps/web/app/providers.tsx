"use client";

import { ToastProvider } from "@/components/Toast";
import { ThemeProvider } from "@/lib/ThemeProvider";
import { AuthProvider } from "@/lib/AuthContext";
import { ModelProvider } from "@/lib/ModelContext";
import { CrowdAlertProvider } from "@/lib/CrowdAlertContext";
import { AIStudioProvider } from "@/lib/AIStudioContext";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <AuthProvider>
        <ModelProvider>
          <CrowdAlertProvider>
            <ToastProvider>
              <AIStudioProvider>{children}</AIStudioProvider>
            </ToastProvider>
          </CrowdAlertProvider>
        </ModelProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}

