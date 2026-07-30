export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

// ── Types ────────────────────────────────────────────────────────────────────

export type UserData = {
  id: string;
  username: string;
  email: string;
  full_name: string | null;
  role: "admin" | "user";
  max_cameras: number;
  phone: string | null;
  avatar_url: string | null;
  is_active: boolean;
  last_login: string | null;
  created_at: string;
};

export type TokenData = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type CameraData = {
  id: string;
  name: string;
  location: string | null;
  rtsp_url: string | null;
  ip_address: string | null;
  port: number | null;
  camera_type: "rtsp" | "usb" | "file" | "ip";
  status: "online" | "offline" | "error" | "maintenance";
  is_active: boolean;
  is_default: boolean;
  config: Record<string, unknown> | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
};

export type UserCameraGroup = {
  user_id: string;
  username: string;
  full_name: string | null;
  email: string;
  is_active: boolean;
  max_cameras: number;
  cameras: CameraData[];
  default_camera_count: number;
  additional_camera_count: number;
};

export type CameraPermissionData = {
  id: string;
  user_id: string;
  camera_id: string;
  permission: "view" | "manage" | "admin";
  created_at: string;
};

export type APIError = {
  error?: string;
  detail?: string;
  message?: string;
  status_code?: number;
};

// ── Token Management ──────────────────────────────────────────────────────────

const TOKEN_KEY = "surveillance_access_token";
const REFRESH_KEY = "surveillance_refresh_token";

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(TOKEN_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

// ── API Client ────────────────────────────────────────────────────────────────

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorData: APIError = {};
    try {
      errorData = await response.json();
    } catch {
      // ignore parse errors
    }
    const message =
      errorData.detail || errorData.error || errorData.message || `خطأ ${response.status}`;
    throw new Error(message);
  }

  return response.json();
}

// ── Auth API ──────────────────────────────────────────────────────────────────

export async function register(data: {
  username: string;
  email: string;
  password: string;
  full_name?: string;
}): Promise<TokenData> {
  const result = await apiFetch<TokenData>("/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
  setTokens(result.access_token, result.refresh_token);
  return result;
}

export async function login(
  username: string,
  password: string,
): Promise<TokenData> {
  const result = await apiFetch<TokenData>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  setTokens(result.access_token, result.refresh_token);
  return result;
}

export async function refreshToken(): Promise<TokenData | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  try {
    const result = await apiFetch<TokenData>("/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refresh }),
    });
    setTokens(result.access_token, result.refresh_token);
    return result;
  } catch {
    clearTokens();
    return null;
  }
}

export async function logout(): Promise<void> {
  try {
    await apiFetch("/auth/logout", { method: "POST" });
  } catch {
    // ignore errors
  }
  clearTokens();
}

export async function getMe(): Promise<UserData> {
  return apiFetch<UserData>("/auth/me");
}

export async function updateProfile(data: {
  full_name?: string;
  email?: string;
  phone?: string;
}): Promise<UserData> {
  return apiFetch<UserData>("/auth/me", {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function changePassword(
  oldPassword: string,
  newPassword: string,
): Promise<void> {
  await apiFetch("/auth/me/change-password", {
    method: "POST",
    body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
  });
}

// ── Admin API ─────────────────────────────────────────────────────────────────

export async function listUsers(): Promise<UserData[]> {
  return apiFetch<UserData[]>("/auth/users");
}

export async function getUser(userId: string): Promise<UserData> {
  return apiFetch<UserData>(`/auth/users/${userId}`);
}

export async function updateUser(
  userId: string,
  data: Record<string, unknown>,
): Promise<UserData> {
  return apiFetch<UserData>(`/auth/users/${userId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function deleteUser(userId: string): Promise<void> {
  await apiFetch(`/auth/users/${userId}`, { method: "DELETE" });
}

// ── Cameras API ───────────────────────────────────────────────────────────────

export async function listCameras(): Promise<CameraData[]> {
  return apiFetch<CameraData[]>("/cameras/");
}

export async function getCamera(cameraId: string): Promise<CameraData> {
  return apiFetch<CameraData>(`/cameras/${cameraId}`);
}

export async function createCamera(data: {
  name: string;
  location?: string;
  rtsp_url?: string;
  ip_address?: string;
  port?: number;
  camera_type?: string;
  config?: Record<string, unknown>;
}): Promise<CameraData> {
  return apiFetch<CameraData>("/cameras/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function updateCamera(
  cameraId: string,
  data: Record<string, unknown>,
): Promise<CameraData> {
  return apiFetch<CameraData>(`/cameras/${cameraId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function deleteCamera(cameraId: string): Promise<void> {
  await apiFetch(`/cameras/${cameraId}`, { method: "DELETE" });
}

export async function testCameraConnection(cameraId: string): Promise<CameraData> {
  return apiFetch<CameraData>(`/cameras/${cameraId}/test`, { method: "POST" });
}

export async function listCameraPermissions(
  cameraId: string,
): Promise<CameraPermissionData[]> {
  return apiFetch<CameraPermissionData[]>(`/cameras/${cameraId}/permissions`);

}

export async function grantCameraPermission(data: {
  user_id: string;
  camera_id: string;
  permission: string;
}): Promise<CameraPermissionData> {
  return apiFetch<CameraPermissionData>("/cameras/permissions", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export async function revokeCameraPermission(
  permissionId: string,
): Promise<void> {
  await apiFetch(`/cameras/permissions/${permissionId}`, { method: "DELETE" });
}

export async function listCamerasByUser(): Promise<UserCameraGroup[]> {
  return apiFetch<UserCameraGroup[]>("/cameras/by-user");
}

// ── Analytics API ────────────────────────────────────────────────────────────

export type StatsData = {
  users: {
    total: number;
    active: number;
    new_this_month: number;
    by_role: Record<string, number>;
  };
  cameras: {
    total: number;
    online: number;
    offline: number;
    permissions_granted: number;
  };
  activity: {
    total_events: number;
    recent_month: number;
    top_actions: { action: string; count: number }[];
  };
};

export type TimelinePoint = { date: string; count: number };
export type GrowthPoint = { date: string; signups: number; total: number };

export async function getDashboardStats(): Promise<StatsData> {
  return apiFetch<StatsData>("/analytics/stats");
}

export async function getActivityTimeline(days = 14): Promise<TimelinePoint[]> {
  return apiFetch<TimelinePoint[]>(`/analytics/activity-timeline?days=${days}`);
}

export async function getUserGrowth(days = 30): Promise<GrowthPoint[]> {
  return apiFetch<GrowthPoint[]>(`/analytics/user-growth?days=${days}`);
}
