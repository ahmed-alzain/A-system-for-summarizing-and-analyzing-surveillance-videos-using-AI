"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  AlertTriangle,
  BarChart3,
  Bell,
  ClipboardList,
  Crown,
  Home,
  Key,
  LogOut,
  Menu,
  Search,
  Settings,
  User,
  Users,
  X,
} from "lucide-react";

import { useAuth } from "@/lib/AuthContext";
import { useNotifications } from "@/lib/notifications";
import { useCrowdAlerts } from "@/lib/CrowdAlertContext";
import { ThemeToggle } from "./ThemeToggle";

const navigation = [
  { href: "/", label: "الرئيسية" },
  { href: "/summarization", label: "تلخيص الفيديو" },
  { href: "/crowd-counting", label: "عد الحشود" },
  { href: "/video-search", label: "البحث في الفيديو" },
];

const navIcons: Record<string, React.ReactNode> = {
  "/": <Home size={16} />,
  "/summarization": <ClipboardList size={16} />,
  "/crowd-counting": <Users size={16} />,
  "/video-search": <Search size={16} />,
};

export function SiteHeader() {
  const pathname = usePathname();
  const { user, logout, loading } = useAuth();
  const { status: wsStatus, unreadCount, connect, disconnect } = useNotifications();
  const { alerts: crowdAlerts, unreadAlerts, markAllRead: markCrowdRead, removeAlert } = useCrowdAlerts();
  const [menuOpen, setMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  // Connect WebSocket when user logs in
  useEffect(() => {
    if (user) {
      connect();
    } else {
      disconnect();
    }
  }, [user, connect, disconnect]);

  const isActive = useCallback(
    (href: string) => {
      if (href.startsWith("/#")) return false;
      return pathname === href;
    },
    [pathname],
  );

  const handleLogout = useCallback(async () => {
    await logout();
    setMenuOpen(false);
  }, [logout]);

  return (
    <>
      <header className="site-header" role="banner">
        {/* ── Brand / Logo ── */}
        <div className="site-header__brand">
          <img
            src="https://www.isu.edu.sy/images/logo.jpg"
            alt="شعار جامعة الشام العالمية"
            className="site-header__logo"
          />
          <div className="site-header__brand-text">
            <strong>جامعة الشام العالمية</strong>
            <span>منصة تحليل فيديوهات المراقبة بالذكاء الاصطناعي</span>
          </div>
        </div>

        {/* ── Desktop Navigation Links ── */}
        <nav className="site-header__nav" aria-label="التنقل الرئيسي">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`site-header__link ${isActive(item.href) ? "site-header__link--active" : ""}`}
              aria-current={isActive(item.href) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
        </nav>

        {/* ── Actions (Auth + Theme) ── */}
        <div className="site-header__actions">
          {loading ? null : user ? (
            <>
              <span className="auth-header-badge">
                {user.role === "admin" ? (
                  <Crown size={14} style={{ color: "#f59e0b" }} />
                ) : (
                  <User size={14} />
                )}
                <span className="auth-header-name">{user.full_name || user.username}</span>
              </span>

              <Link
                href="/profile"
                className="auth-header-btn"
                title="الملف الشخصي"
              >
                <User size={18} />
              </Link>

              <div className="notif-wrapper">
                <button
                  className="auth-header-btn"
                  onClick={() => setNotifOpen(!notifOpen)}
                  title="الإشعارات"
                >
                  <Bell size={18} />
                  {(unreadCount > 0 || unreadAlerts.length > 0) && (
                    <span className="notif-badge">{unreadCount + unreadAlerts.length > 9 ? "9+" : unreadCount + unreadAlerts.length}</span>
                  )}
                </button>
                {notifOpen && (
                  <div className="notif-dropdown glass-card" onClick={() => setNotifOpen(false)}>
                    <div className="notif-dropdown__head">
                      <strong>الإشعارات</strong>
                      <span className="notif-dropdown__status">
                        <span
                          style={{
                            display: "inline-block",
                            width: 8,
                            height: 8,
                            borderRadius: "50%",
                            background: wsStatus === "connected" ? "#22c55e" : "#ef4444",
                            marginLeft: 6,
                          }}
                        />
                        {wsStatus === "connected" ? "متصل" : "غير متصل"}
                      </span>
                    </div>
                    <div className="notif-dropdown__list">
                      {unreadAlerts.length > 0 && (
                        <div className="notif-crowd-section">
                          <div className="notif-crowd-section__header">
                            <AlertTriangle size={15} style={{ color: "#f59e0b", marginLeft: "6px" }} />
                            <span>تنبيهات الحشد</span>
                            <button
                              className="notif-crowd-section__clear"
                              onClick={(e) => { e.stopPropagation(); markCrowdRead(); }}
                            >
                              تعليم كمقروء
                            </button>
                          </div>
                          {unreadAlerts.map((alert) => (
                            <div key={alert.id} className="notif-crowd-item" onClick={(e) => e.stopPropagation()}>
                              <div className="notif-crowd-item__header">
                                <span className="notif-crowd-item__badge" style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
                                  <AlertTriangle size={12} /> تجاوز
                                </span>
                                <span className="notif-crowd-item__time">
                                  {alert.timestamp.toLocaleTimeString('ar-SA', { hour: '2-digit', minute: '2-digit' })}
                                </span>
                              </div>
                              <div className="notif-crowd-item__details">
                                <span>العدد الحالي: <strong>{alert.count}</strong></span>
                                <span>الحد الأقصى: <strong>{alert.threshold}</strong></span>
                              </div>
                              <div className="notif-crowd-item__meta">
                                <span>أعلى عدد: {alert.maxCount}</span>
                                <span>فريد: {alert.uniqueCount}</span>
                              </div>
                              <button
                                className="notif-crowd-item__dismiss"
                                onClick={(e) => { e.stopPropagation(); removeAlert(alert.id); }}
                              >
                                ✕
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                      {crowdAlerts.length === 0 && unreadCount === 0 && (
                        <p className="notif-empty">لا توجد إشعارات جديدة</p>
                      )}
                      {unreadCount > 0 && (
                        <p className="notif-empty" style={{ marginTop: unreadAlerts.length > 0 ? 8 : 0 }}>
                          {unreadCount} إشعار غير مقروء
                        </p>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {user.role === "admin" && (
                <Link href="/dashboard" className="auth-header-btn" title="لوحة التحكم">
                  <Settings size={18} />
                </Link>
              )}

              <button className="auth-header-btn" onClick={handleLogout} title="تسجيل الخروج">
                <LogOut size={18} />
              </button>
            </>
          ) : (
            <Link href="/auth/login" className="auth-header-btn auth-header-btn--login">
              <Key size={16} />
              <span>دخول</span>
            </Link>
          )}

          <div className="site-header__divider" />

          <ThemeToggle />
        </div>

        {/* Mobile menu toggle */}
        <button
          className="site-header__mobile-toggle"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label="القائمة"
        >
          {menuOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
      </header>

      {/* Mobile menu */}
      {menuOpen && (
        <div className="mobile-menu glass-card">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`mobile-menu__link ${isActive(item.href) ? "mobile-menu__link--active" : ""}`}
              onClick={() => setMenuOpen(false)}
            >
              <span className="mobile-menu__icon">{navIcons[item.href]}</span>
              {item.label}
            </Link>
          ))}
          <hr className="mobile-menu__divider" />
          {user ? (
            <>
              <span className="mobile-menu__user">
                {user.role === "admin" ? (
                  <Crown size={14} style={{ color: "#f59e0b", marginLeft: 6 }} />
                ) : (
                  <User size={14} style={{ marginLeft: 6 }} />
                )}
                {user.full_name || user.username}
              </span>
              <Link href="/profile" className="mobile-menu__link" onClick={() => setMenuOpen(false)}>
                <User size={16} style={{ marginLeft: 8 }} />
                الملف الشخصي
              </Link>
              {user.role === "admin" && (
                <Link href="/dashboard" className="mobile-menu__link" onClick={() => setMenuOpen(false)}>
                  <BarChart3 size={16} style={{ marginLeft: 8 }} />
                  لوحة التحكم
                </Link>
              )}
              <button className="mobile-menu__link mobile-menu__link--logout" onClick={handleLogout}>
                <LogOut size={16} style={{ marginLeft: 8 }} />
                تسجيل الخروج
              </button>
            </>
          ) : (
            <Link href="/auth/login" className="mobile-menu__link" onClick={() => setMenuOpen(false)}>
              <Key size={16} style={{ marginLeft: 8 }} />
              تسجيل الدخول
            </Link>
          )}
        </div>
      )}

      {/* Bottom Navigation Bar — mobile only */}
      <nav className="bottom-nav" aria-label="التنقل السفلي للجوال">
        {navigation.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`bottom-nav__link ${isActive(item.href) ? "bottom-nav__link--active" : ""}`}
            aria-current={isActive(item.href) ? "page" : undefined}
          >
            <span className="bottom-nav__icon">{navIcons[item.href] ?? "•"}</span>
            <span className="bottom-nav__label">{item.label}</span>
          </Link>
        ))}
      </nav>
    </>
  );
}
