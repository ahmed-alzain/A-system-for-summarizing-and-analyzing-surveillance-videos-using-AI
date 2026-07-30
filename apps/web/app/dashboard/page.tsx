"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  BarChart3,
  Camera,
  ClipboardList,
  Globe,
  Link2,
  Lock,
  MapPin,
  Trash2,
  TrendingUp,
  User,
  Users,
} from "lucide-react";

import { useAuth } from "@/lib/AuthContext";
import type { CameraData, CameraPermissionData, StatsData, TimelinePoint, GrowthPoint, UserData, UserCameraGroup } from "@/lib/auth-api";
import {
  listUsers,
  updateUser,
  deleteUser,
  listCameras,
  updateCamera,
  deleteCamera,
  getDashboardStats,
  getActivityTimeline,
  getUserGrowth,
  listCamerasByUser,
} from "@/lib/auth-api";

// ── Bar Chart Component (pure CSS) ───────────────────────────────────────────

function SimpleBarChart({ data, height = 120 }: { data: TimelinePoint[]; height?: number }) {
  if (!data.length) return <p style={{ color: "var(--text-soft)" }}>لا توجد بيانات</p>;
  const maxVal = Math.max(...data.map((d) => d.count), 1);
  return (
    <div className="chart-bars" style={{ height: `${height}px` }}>
      {data.map((pt) => (
        <div key={pt.date} className="chart-bar-col" title={`${pt.date}: ${pt.count}`}>
          <div
            className="chart-bar-fill"
            style={{ height: `${(pt.count / maxVal) * 100}%` }}
          />
        </div>
      ))}
    </div>
  );
}

function SimpleLineChart({
  data,
  height = 120,
}: {
  data: GrowthPoint[];
  height?: number;
}) {
  if (!data.length) return <p style={{ color: "var(--text-soft)" }}>لا توجد بيانات</p>;
  const maxVal = Math.max(...data.map((d) => d.total), 1);
  return (
    <div className="chart-bars" style={{ height: `${height}px` }}>
      {data.map((pt) => (
        <div key={pt.date} className="chart-bar-col" title={`${pt.date}: ${pt.total}`}>
          <div
            className="chart-line-fill"
            style={{ height: `${(pt.total / maxVal) * 100}%` }}
          >
            <span className="chart-dot" />
          </div>
        </div>
      ))}
    </div>
  );
}

// ── Tab Bar ──────────────────────────────────────────────────────────────────

function TabBar({
  tabs,
  active,
  onChange,
}: {
  tabs: { id: string; label: string; icon: React.ReactNode }[];
  active: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="dash-tabs">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          className={`dash-tab ${active === tab.id ? "dash-tab--active" : ""}`}
          onClick={() => onChange(tab.id)}
        >
          <span>{tab.icon}</span>
          {tab.label}
        </button>
      ))}
    </div>
  );
}

// ── Analytics Tab ────────────────────────────────────────────────────────────

function AnalyticsTab() {
  const [stats, setStats] = useState<StatsData | null>(null);
  const [timeline, setTimeline] = useState<TimelinePoint[]>([]);
  const [growth, setGrowth] = useState<GrowthPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const fetched = useRef(false);

  useEffect(() => {
    if (fetched.current) return;
    fetched.current = true;
    Promise.all([
      getDashboardStats(),
      getActivityTimeline(14),
      getUserGrowth(30),
    ])
      .then(([s, t, g]) => {
        setStats(s);
        setTimeline(t);
        setGrowth(g);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "فشل تحميل التحليلات"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="dash-loading">جاري تحميل التحليلات...</div>;
  if (error) return <div className="dash-error">{error}</div>;
  if (!stats) return null;

  return (
    <>
      {/* KPI Cards */}
      <div className="analytics-kpis">
        <div className="kpi-card glass-card">
          <span className="kpi-icon"><Users size={24} /></span>
          <div>
            <strong className="kpi-value">{stats.users.total}</strong>
            <span className="kpi-label">إجمالي المستخدمين</span>
          </div>
          <span className="kpi-trend">+{stats.users.new_this_month} هذا الشهر</span>
        </div>
        <div className="kpi-card glass-card">
          <span className="kpi-icon"><Camera size={24} /></span>
          <div>
            <strong className="kpi-value">{stats.cameras.total}</strong>
            <span className="kpi-label">الكاميرات</span>
          </div>
          <span className="kpi-trend">{stats.cameras.online} متصل · {stats.cameras.offline} غير متصل</span>
        </div>
        <div className="kpi-card glass-card">
          <span className="kpi-icon"><Lock size={24} /></span>
          <div>
            <strong className="kpi-value">{stats.cameras.permissions_granted}</strong>
            <span className="kpi-label">صلاحيات ممنوحة</span>
          </div>
        </div>
        <div className="kpi-card glass-card">
          <span className="kpi-icon"><ClipboardList size={24} /></span>
          <div>
            <strong className="kpi-value">{stats.activity.total_events}</strong>
            <span className="kpi-label">حدث مسجل</span>
          </div>
          <span className="kpi-trend">{stats.activity.recent_month} آخر 30 يوم</span>
        </div>
      </div>

      {/* Charts Row */}
      <div className="analytics-charts">
        <div className="chart-card glass-card">
          <h4><BarChart3 size={18} style={{ marginLeft: 8, verticalAlign: "middle" }} />النشاط اليومي (آخر 14 يوم)</h4>
          <SimpleBarChart data={timeline} height={140} />
          <div className="chart-labels">
            {timeline.filter((_, i) => i % 3 === 0).map((pt) => (
              <span key={pt.date} className="chart-label">{pt.date.slice(5)}</span>
            ))}
          </div>
        </div>
        <div className="chart-card glass-card">
          <h4><TrendingUp size={18} style={{ marginLeft: 8, verticalAlign: "middle" }} />نمو المستخدمين (آخر 30 يوم)</h4>
          <SimpleLineChart data={growth} height={140} />
          <div className="chart-labels">
            {growth.filter((_, i) => i % 5 === 0).map((pt) => (
              <span key={pt.date} className="chart-label">{pt.date.slice(5)}</span>
            ))}
          </div>
        </div>
      </div>

      {/* Recent Activity */}
      {stats.activity.top_actions.length > 0 && (
        <div className="dash-section" style={{ marginTop: "1.5rem" }}>
          <div className="dash-section__head">
            <h4>أكثر الإجراءات شيوعاً</h4>
          </div>
          <div className="dash-table-shell">
            <table className="dash-table">
              <thead>
                <tr>
                  <th>الإجراء</th>
                  <th>عدد المرات</th>
                </tr>
              </thead>
              <tbody>
                {stats.activity.top_actions.map((act) => (
                  <tr key={act.action}>
                    <td>{act.action}</td>
                    <td>{act.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}

// ── Users Tab ────────────────────────────────────────────────────────────────

function UsersTab() {
  const [users, setUsers] = useState<UserData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listUsers();
      setUsers(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "فشل تحميل المستخدمين");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleRoleChange = async (userId: string, role: string) => {
    try {
      await updateUser(userId, { role });
      await fetchUsers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل تحديث الدور");
    }
  };

  const handleMaxCamerasChange = async (userId: string, maxCameras: number) => {
    try {
      await updateUser(userId, { max_cameras: maxCameras });
      await fetchUsers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل تحديث الحد");
    }
  };

  const handleToggleActive = async (userId: string, isActive: boolean) => {
    try {
      await updateUser(userId, { is_active: !isActive });
      await fetchUsers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل تحديث الحالة");
    }
  };

  const handleDelete = async (userId: string, username: string) => {
    if (!confirm(`هل أنت متأكد من حذف المستخدم "${username}"؟`)) return;
    try {
      await deleteUser(userId);
      await fetchUsers();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل حذف المستخدم");
    }
  };

  if (loading) return <div className="dash-loading">جاري التحميل...</div>;
  if (error) return <div className="dash-error">{error}</div>;

  return (
    <div className="dash-section">
      <div className="dash-section__head">
        <h3>إدارة المستخدمين</h3>
        <span className="dash-badge">{users.length} مستخدم</span>
      </div>
      <div className="dash-table-shell">
        <table className="dash-table">
          <thead>
            <tr>
              <th>اسم المستخدم</th>
              <th>البريد الإلكتروني</th>
              <th>الدور</th>
              <th>حد الكاميرات</th>
              <th>الحالة</th>
              <th>آخر دخول</th>
              <th>إجراءات</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id}>
                <td>
                  <div className="dash-user-cell">
                    <span className="dash-user-avatar">
                      {user.full_name?.[0] || user.username[0]}
                    </span>
                    <div>
                      <strong>{user.full_name || user.username}</strong>
                      <span className="dash-user-name">@{user.username}</span>
                    </div>
                  </div>
                </td>
                <td>{user.email}</td>
                <td>
                  <select
                    className="dash-select"
                    value={user.role}
                    onChange={(e) => handleRoleChange(user.id, e.target.value)}
                  >
                    <option value="admin">مسؤول</option>
                    <option value="user">مستخدم</option>
                  </select>
                </td>
                <td>
                  <input
                    type="number"
                    className="dash-select"
                    min={0}
                    max={100}
                    value={user.max_cameras ?? 0}
                    onChange={(e) => handleMaxCamerasChange(user.id, parseInt(e.target.value) || 0)}
                    title="الحد الأقصى للكاميرات (0 = بلا حد)"
                    style={{ width: 60, textAlign: "center" }}
                  />
                </td>
                <td>
                  <button
                    className={`dash-status-btn ${user.is_active ? "dash-status-btn--active" : "dash-status-btn--inactive"}`}
                    onClick={() => handleToggleActive(user.id, user.is_active)}
                  >
                    {user.is_active ? "نشط" : "موقوف"}
                  </button>
                </td>
                <td className="dash-date">
                  {user.last_login
                    ? new Date(user.last_login).toLocaleDateString("ar-SA")
                    : "—"}
                </td>
                <td>
                  <button
                    className="dash-action-btn dash-action-btn--danger"
                    onClick={() => handleDelete(user.id, user.username)}
                    title="حذف المستخدم"
                  >
                    <Trash2 size={16} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ── Cameras Tab ──────────────────────────────────────────────────────────────

function CamerasTab() {
  const [userGroups, setUserGroups] = useState<UserCameraGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedUser, setExpandedUser] = useState<string | null>(null);

  const fetchGroups = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listCamerasByUser();
      setUserGroups(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "فشل تحميل الكاميرات");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchGroups();
  }, [fetchGroups]);

  const handleDeleteCamera = async (cameraId: string, name: string) => {
    if (!confirm(`هل أنت متأكد من حذف الكاميرا "${name}"؟`)) return;
    try {
      await deleteCamera(cameraId);
      await fetchGroups();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل حذف الكاميرا");
    }
  };

  const handleToggleCamera = async (cameraId: string, isActive: boolean) => {
    try {
      await updateCamera(cameraId, { is_active: !isActive });
      await fetchGroups();
    } catch (err) {
      alert(err instanceof Error ? err.message : "فشل تحديث حالة الكاميرا");
    }
  };

  const totalCameras = userGroups.reduce((sum, g) => sum + g.cameras.length, 0);

  if (loading) return <div className="dash-loading">جاري التحميل...</div>;
  if (error) return <div className="dash-error">{error}</div>;

  return (
    <div className="dash-section">
      <div className="dash-section__head">
        <h3>إدارة الكاميرات</h3>
        <span className="dash-badge">{totalCameras} كاميرا · {userGroups.length} مستخدم</span>
      </div>

      {userGroups.length === 0 ? (
        <div className="dash-empty">لا توجد مستخدمون حتى الآن</div>
      ) : (
        <div className="dash-user-cameras-list">
          {userGroups.map((group) => (
            <div key={group.user_id} className="dash-user-cameras-group glass-card">
              <div
                className="dash-user-cameras-group__header"
                onClick={() => setExpandedUser(expandedUser === group.user_id ? null : group.user_id)}
                style={{ cursor: "pointer" }}
              >
                <div className="dash-user-cell">
                  <span className="dash-user-avatar">
                    {group.full_name?.[0] || group.username[0]}
                  </span>
                  <div>
                    <strong>{group.full_name || group.username}</strong>
                    <span className="dash-user-name">@{group.username}</span>
                  </div>
                </div>
                <div className="dash-user-cameras-stats">
                  <span className="dash-badge dash-badge--default">
                    افتراضية: {group.default_camera_count}
                  </span>
                  <span className="dash-badge dash-badge--extra">
                    إضافية: {group.additional_camera_count}/{group.max_cameras}
                  </span>
                  <span className={`dash-status-btn ${group.is_active ? "dash-status-btn--active" : "dash-status-btn--inactive"}`}>
                    {group.is_active ? "نشط" : "موقوف"}
                  </span>
                </div>
              </div>

              {expandedUser === group.user_id && (
                <div className="dash-user-cameras-group__body">
                  {group.cameras.length === 0 ? (
                    <div className="dash-empty" style={{ padding: "1rem" }}>لا توجد كاميرات</div>
                  ) : (
                    <div className="dash-cameras-grid">
                      {group.cameras.map((camera) => (
                        <div key={camera.id} className="dash-camera-card glass-card">
                          <div className="dash-camera-card__head">
                            <div>
                              <span className="dash-camera-icon"><Camera size={20} /></span>
                              <span className="dash-camera-name">{camera.name}</span>
                              {camera.is_default && (
                                <span className="dash-badge dash-badge--default" style={{ marginRight: 6, fontSize: "0.7rem" }}>
                                  افتراضية
                                </span>
                              )}
                            </div>
                            <span className={`dash-camera-status dash-camera-status--${camera.status}`}>
                              {camera.status === "online" ? "متصل" : camera.status === "offline" ? "غير متصل" : camera.status}
                            </span>
                          </div>
                          <div className="dash-camera-info">
                            {camera.location && <p><MapPin size={14} style={{ marginLeft: 6 }} />{camera.location}</p>}
                            {camera.ip_address && <p><Globe size={14} style={{ marginLeft: 6 }} />{camera.ip_address}:{camera.port || "554"}</p>}
                            {camera.rtsp_url && (
                              <p className="dash-camera-rtsp" title={camera.rtsp_url}>
                                <Link2 size={14} style={{ marginLeft: 6 }} />{camera.rtsp_url.slice(0, 40)}...
                              </p>
                            )}
                            <p>نوع: {camera.camera_type}</p>
                          </div>
                          <div className="dash-camera-card__actions">
                            <button
                              className={`dash-status-btn ${camera.is_active ? "dash-status-btn--active" : "dash-status-btn--inactive"}`}
                              onClick={() => handleToggleCamera(camera.id, camera.is_active)}
                            >
                              {camera.is_active ? "مفعلة" : "معطلة"}
                            </button>
                            <button className="dash-action-btn dash-action-btn--danger" onClick={() => handleDeleteCamera(camera.id, camera.name)} title="حذف الكاميرا">
                              <Trash2 size={16} />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Dashboard Page ───────────────────────────────────────────────────────────

const TABS = [
  { id: "analytics", label: "التحليلات", icon: <BarChart3 size={16} /> },
  { id: "users", label: "المستخدمين", icon: <Users size={16} /> },
  { id: "cameras", label: "الكاميرات", icon: <Camera size={16} /> },
];

export default function DashboardPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState("analytics");

  useEffect(() => {
    if (!loading && (!user || user.role !== "admin")) {
      router.push("/auth/login");
    }
  }, [user, loading, router]);

  if (loading || !user) {
    return (
      <main className="auth-page">
        <div className="auth-container" style={{ textAlign: "center", paddingTop: "4rem" }}>
          <div className="loading-ring" />
          <p style={{ marginTop: "1rem", color: "var(--text-soft)" }}>جاري التحقق من الصلاحية...</p>
        </div>
      </main>
    );
  }

  if (user.role !== "admin") {
    return (
      <main className="auth-page">
        <div className="auth-container" style={{ textAlign: "center", paddingTop: "4rem" }}>
          <h2>غير مصرح بالوصول</h2>
          <p style={{ color: "var(--text-soft)", marginTop: "0.5rem" }}>هذه الصفحة مخصصة للمسؤولين فقط</p>
          <Link href="/" className="secondary-cta" style={{ marginTop: "1.5rem", display: "inline-flex" }}>العودة للرئيسية</Link>
        </div>
      </main>
    );
  }

  return (
    <main className="auth-page">
      <div className="auth-page__glow" />
      <div className="auth-page__glow auth-page__glow--two" />

      <div className="dash-container">
        <div className="dash-header glass-card">
          <div>
            <h1 className="dash-title">لوحة التحكم</h1>
            <p className="dash-subtitle">مرحباً، {user.full_name || user.username} — لوحة إدارة النظام</p>
          </div>
          <Link href="/" className="secondary-cta">← الرئيسية</Link>
        </div>

        <TabBar tabs={TABS} active={activeTab} onChange={setActiveTab} />

        <div className="dash-content">
          {activeTab === "analytics" && <AnalyticsTab />}
          {activeTab === "users" && <UsersTab />}
          {activeTab === "cameras" && <CamerasTab />}
        </div>
      </div>
    </main>
  );
}
