"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  Crown,
  Lock,
  Save,
  User,
  CheckCircle,
  XCircle,
} from "lucide-react";

import { useAuth } from "@/lib/AuthContext";
import { changePassword, updateProfile } from "@/lib/auth-api";

type TabId = "profile" | "security";

export default function ProfilePage() {
  const router = useRouter();
  const { user, loading, refresh } = useAuth();
  const [activeTab, setActiveTab] = useState<TabId>("profile");

  // ── Profile Form ──
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  // ── Password Form ──
  const [oldPw, setOldPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [changingPw, setChangingPw] = useState(false);
  const [pwMsg, setPwMsg] = useState<string | null>(null);

  // Populate form from user data
  useEffect(() => {
    if (user) {
      setFullName(user.full_name || "");
      setEmail(user.email);
      setPhone(user.phone || "");
    }
  }, [user]);

  // Redirect if not logged in
  useEffect(() => {
    if (!loading && !user) {
      router.push("/auth/login");
    }
  }, [user, loading, router]);

  const handleSaveProfile = useCallback(async () => {
    setSaving(true);
    setSaveMsg(null);
    try {
      await updateProfile({ full_name: fullName, email, phone: phone || undefined });
      await refresh();
      setSaveMsg("تم حفظ التغييرات بنجاح");
    } catch (err) {
      setSaveMsg(`خطأ: ${err instanceof Error ? err.message : "حدث خطأ"}`);
    } finally {
      setSaving(false);
    }
  }, [fullName, email, phone, refresh]);

  const handleChangePassword = useCallback(async () => {
    if (newPw !== confirmPw) {
      setPwMsg("كلمة المرور الجديدة وتأكيدها غير متطابقين");
      return;
    }
    if (newPw.length < 6) {
      setPwMsg("كلمة المرور يجب أن تكون 6 أحرف على الأقل");
      return;
    }
    setChangingPw(true);
    setPwMsg(null);
    try {
      await changePassword(oldPw, newPw);
      setPwMsg("تم تغيير كلمة المرور بنجاح");
      setOldPw("");
      setNewPw("");
      setConfirmPw("");
    } catch (err) {
      setPwMsg(`خطأ: ${err instanceof Error ? err.message : "حدث خطأ"}`);
    } finally {
      setChangingPw(false);
    }
  }, [oldPw, newPw, confirmPw]);

  if (loading || !user) {
    return (
      <main className="auth-page">
        <div className="auth-container" style={{ textAlign: "center", paddingTop: "4rem" }}>
          <div className="loading-ring" />
        </div>
      </main>
    );
  }

  return (
    <main className="auth-page">
      <div className="auth-page__glow" />
      <div className="auth-page__glow auth-page__glow--two" />

      <div className="profile-container">
        {/* Header */}
        <div className="profile-header glass-card">
          <div className="profile-header__avatar">
            {user.full_name?.[0] || user.username[0]}
          </div>
          <div>
            <h1 className="dash-title">{user.full_name || user.username}</h1>
            <p className="dash-subtitle">
              @{user.username} ·
              {user.role === "admin" ? (
                <><Crown size={14} style={{ margin: "0 6px", color: "#f59e0b" }} /> مسؤول</>
              ) : (
                <><User size={14} style={{ margin: "0 6px" }} /> مستخدم</>
              )}
            </p>
          </div>
          <Link href="/" className="secondary-cta" style={{ marginRight: "auto" }}>
            ← الرئيسية
          </Link>
        </div>

        {/* Tabs */}
        <div className="profile-tabs">
          <button
            className={`profile-tab ${activeTab === "profile" ? "profile-tab--active" : ""}`}
            onClick={() => setActiveTab("profile")}
          >
            <User size={16} style={{ marginLeft: 8 }} />
            الملف الشخصي
          </button>
          <button
            className={`profile-tab ${activeTab === "security" ? "profile-tab--active" : ""}`}
            onClick={() => setActiveTab("security")}
          >
            <Lock size={16} style={{ marginLeft: 8 }} />
            الأمان
          </button>
        </div>

        {/* Profile Tab */}
        {activeTab === "profile" && (
          <div className="profile-card glass-card">
            <h3>معلومات الحساب</h3>

            <div className="auth-field">
              <label>اسم المستخدم</label>
              <input type="text" value={user.username} disabled className="auth-input--disabled" />
              <span className="auth-field__hint">لا يمكن تغيير اسم المستخدم</span>
            </div>

            <div className="auth-field">
              <label>الاسم الكامل</label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="الاسم الكامل"
              />
            </div>

            <div className="auth-field">
              <label>البريد الإلكتروني</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="البريد الإلكتروني"
              />
            </div>

            <div className="auth-field">
              <label>رقم الهاتف</label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="رقم الهاتف (اختياري)"
              />
            </div>

            <div className="auth-field">
              <label>تاريخ التسجيل</label>
              <input
                type="text"
                value={new Date(user.created_at).toLocaleDateString("ar-SA", {
                  year: "numeric", month: "long", day: "numeric",
                })}
                disabled
                className="auth-input--disabled"
              />
            </div>

            {saveMsg && (
              <p className={`profile-msg ${saveMsg.startsWith("خطأ") ? "profile-msg--error" : "profile-msg--success"}`}>
                {saveMsg.startsWith("خطأ") ? <XCircle size={16} style={{ marginLeft: 6 }} /> : <CheckCircle size={16} style={{ marginLeft: 6 }} />}
                {saveMsg}
              </p>
            )}

            <button
              className="auth-submit primary-cta"
              onClick={handleSaveProfile}
              disabled={saving}
              style={{ marginTop: "1rem" }}
            >
              {saving ? "جاري الحفظ..." : <><Save size={18} style={{ marginLeft: 8 }} /> حفظ التغييرات</>}
            </button>
          </div>
        )}

        {/* Security Tab */}
        {activeTab === "security" && (
          <div className="profile-card glass-card">
            <h3><Lock size={18} style={{ marginLeft: 8 }} /> تغيير كلمة المرور</h3>

            <div className="auth-field">
              <label>كلمة المرور القديمة</label>
              <input
                type="password"
                value={oldPw}
                onChange={(e) => setOldPw(e.target.value)}
                placeholder="كلمة المرور الحالية"
              />
            </div>

            <div className="auth-field">
              <label>كلمة المرور الجديدة</label>
              <input
                type="password"
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                placeholder="كلمة المرور الجديدة"
              />
            </div>

            <div className="auth-field">
              <label>تأكيد كلمة المرور الجديدة</label>
              <input
                type="password"
                value={confirmPw}
                onChange={(e) => setConfirmPw(e.target.value)}
                placeholder="تأكيد كلمة المرور"
              />
            </div>

            {pwMsg && (
              <p className={`profile-msg ${pwMsg.startsWith("خطأ") ? "profile-msg--error" : "profile-msg--success"}`}>
                {pwMsg.startsWith("خطأ") ? <XCircle size={16} style={{ marginLeft: 6 }} /> : <CheckCircle size={16} style={{ marginLeft: 6 }} />}
                {pwMsg}
              </p>
            )}

            <button
              className="auth-submit primary-cta"
              onClick={handleChangePassword}
              disabled={changingPw || !oldPw || !newPw || !confirmPw}
              style={{ marginTop: "1rem" }}
            >
              {changingPw ? "جاري التغيير..." : <><Lock size={18} style={{ marginLeft: 8 }} /> تغيير كلمة المرور</>}
            </button>
          </div>
        )}
      </div>
    </main>
  );
}
