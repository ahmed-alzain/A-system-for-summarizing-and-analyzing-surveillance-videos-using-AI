"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/lib/AuthContext";

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { user, loading, initialized } = useAuth();

  useEffect(() => {
    // Wait until auth state is initialized
    if (!initialized) return;

    // If no user, redirect to login
    if (!user) {
      router.replace("/auth/login");
    }
  }, [user, loading, initialized, router]);

  // Show nothing while loading auth state
  if (!initialized || loading) {
    return (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          minHeight: "100vh",
          gap: 16,
          padding: 32,
        }}
      >
        <div className="loading-ring" />
        <p style={{ color: "var(--text-soft)" }}>جاري التحقق من تسجيل الدخول...</p>
      </div>
    );
  }

  // If not authenticated, render nothing (will redirect via useEffect)
  if (!user) {
    return null;
  }

  // Authenticated — render children
  return <>{children}</>;
}
