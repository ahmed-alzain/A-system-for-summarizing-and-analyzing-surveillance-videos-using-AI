"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Check,
  Edit,
  Lock,
  Mail,
  User,
  Video,
} from "lucide-react";

import { useAuth } from "@/lib/AuthContext";

export default function RegisterPage() {
  const router = useRouter();
  const { register, loading, error } = useAuth();

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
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
      if (!email.trim()) {
        setLocalError("يرجى إدخال البريد الإلكتروني");
        return;
      }
      if (password.length < 6) {
        setLocalError("كلمة المرور يجب أن تكون 6 أحرف على الأقل");
        return;
      }
      if (password !== confirmPassword) {
        setLocalError("كلمتا المرور غير متطابقتين");
        return;
      }

      try {
        await register({
          username: username.trim(),
          email: email.trim(),
          password,
          full_name: fullName.trim() || undefined,
        });
        router.push("/");
      } catch (err) {
        setLocalError(err instanceof Error ? err.message : "فشل إنشاء الحساب");
      }
    },
    [username, email, fullName, password, confirmPassword, register, router],
  );

  return (
    <main className="auth-page">
      <div className="auth-page__glow" />
      <div className="auth-page__glow auth-page__glow--two" />

      <div className="auth-container">
        <div className="auth-card glass-card">
          <div className="auth-header">
            <div className="auth-logo">
              <Video size={32} style={{ color: "var(--accent-cyan)" }} />
            </div>
            <h1 className="auth-title">إنشاء حساب جديد</h1>
            <p className="auth-subtitle">
              أنشئ حسابك للوصول إلى نظام تحليل فيديوهات المراقبة بالذكاء الاصطناعي
            </p>
          </div>

          {displayError && (
            <div className="auth-error">
              <AlertTriangle size={18} style={{ flexShrink: 0 }} />
              <p>{displayError}</p>
            </div>
          )}

          <form className="auth-form" onSubmit={handleSubmit}>
            <div className="auth-field">
              <label htmlFor="username">اسم المستخدم *</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <User size={18} />
                </span>
                <input
                  id="username"
                  type="text"
                  placeholder="اختر اسم مستخدم"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoFocus
                  autoComplete="username"
                  disabled={loading}
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="email">البريد الإلكتروني *</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Mail size={18} />
                </span>
                <input
                  id="email"
                  type="email"
                  placeholder="example@email.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  disabled={loading}
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="fullName">الاسم الكامل</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Edit size={18} />
                </span>
                <input
                  id="fullName"
                  type="text"
                  placeholder="الاسم الكامل (اختياري)"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  disabled={loading}
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="password">كلمة المرور *</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Lock size={18} />
                </span>
                <input
                  id="password"
                  type="password"
                  placeholder="6 أحرف على الأقل"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="new-password"
                  disabled={loading}
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="confirmPassword">تأكيد كلمة المرور *</label>
              <div className="auth-input-wrapper">
                <span className="auth-input-icon">
                  <Check size={18} />
                </span>
                <input
                  id="confirmPassword"
                  type="password"
                  placeholder="أعد إدخال كلمة المرور"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  autoComplete="new-password"
                  disabled={loading}
                />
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
                "إنشاء الحساب →"
              )}
            </button>
          </form>

          <div className="auth-footer">
            <p>
              لديك حساب بالفعل؟{" "}
              <Link href="/auth/login" className="auth-link">
                تسجيل الدخول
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
