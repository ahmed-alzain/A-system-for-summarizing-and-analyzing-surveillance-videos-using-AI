"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Eye,
  EyeOff,
  Key,
  Lock,
  Shield,
  User,
} from "lucide-react";

import { useAuth } from "@/lib/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { login, loading, error } = useAuth();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const displayError = error || localError;

  const handleSubmit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setLocalError(null);

      if (!username.trim()) {
        setLocalError("يرجى إدخال اسم المستخدم");
        return;
      }
      if (!password) {
        setLocalError("يرجى إدخال كلمة المرور");
        return;
      }

      try {
        await login(username.trim(), password);
        router.push("/");
      } catch (err) {
        setLocalError(err instanceof Error ? err.message : "فشل تسجيل الدخول");
      }
    },
    [username, password, login, router],
  );

  return (
    <main className="auth-page">
      <div className="auth-page__glow" />
      <div className="auth-page__glow auth-page__glow--two" />

      <div className="auth-container">
        <div className="auth-card glass-card">
          {/* Logo / Brand */}
          <div className="auth-header">
            <div className="auth-logo">
              <Shield size={32} style={{ color: "var(--accent-cyan)" }} />
            </div>
            <h1 className="auth-title">تسجيل الدخول</h1>
            <p className="auth-subtitle">
              أدخل بيانات حسابك للوصول إلى نظام تحليل فيديوهات المراقبة
            </p>
          </div>

          {/* Error */}
          {displayError && (
            <div className="auth-error">
              <AlertTriangle size={18} style={{ flexShrink: 0 }} />
              <p>{displayError}</p>
            </div>
          )}

          {/* Form */}
          <form className="auth-form" onSubmit={handleSubmit}>
            <div className="auth-field">
              <label htmlFor="username">اسم المستخدم</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <User size={18} />
                </span>
                <input
                  id="username"
                  type="text"
                  placeholder="أدخل اسم المستخدم"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoFocus
                  autoComplete="username"
                  disabled={loading}
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="password">كلمة المرور</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Lock size={18} />
                </span>
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  placeholder="أدخل كلمة المرور"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  disabled={loading}
                />
                <button
                  type="button"
                  className="auth-password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  tabIndex={-1}
                  aria-label={showPassword ? "إخفاء كلمة المرور" : "إظهار كلمة المرور"}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="auth-submit primary-cta"
              disabled={loading}
            >
              {loading ? (
                <span className="auth-spinner" />
              ) : (
                <><Key size={18} style={{ marginLeft: 8 }} /> تسجيل الدخول</>
              )}
            </button>
          </form>

          {/* Footer */}
          <div className="auth-footer">
            <p>
              ليس لديك حساب؟{" "}
              <Link href="/auth/register" className="auth-link">
                إنشاء حساب جديد
              </Link>
            </p>
            <Link href="/" className="auth-link auth-link--back">
              ← العودة للرئيسية
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
