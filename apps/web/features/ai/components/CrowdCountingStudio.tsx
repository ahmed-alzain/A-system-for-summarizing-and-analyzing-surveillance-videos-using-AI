"use client";

import { useMemo, useState, useEffect, useRef, useCallback, type ChangeEvent, type DragEvent, type FormEvent } from "react";

import { toAbsoluteMediaUrl, type CrowdRecord } from "../api";
import { useCrowdCountUpload } from "../hooks";
import { useToast } from "@/components/Toast";
import { LiveCountBadge } from "@/components/LiveCountBadge";
import { listCameras, createCamera, updateCamera, deleteCamera, testCameraConnection, type CameraData } from "@/lib/auth-api";
import { useCrowdAlerts } from "@/lib/CrowdAlertContext";

const steps = [
  {
    title: "استقبال الفيديو",
    description: "رفع الفيديو الأصلي إلى الخادم وعرض معاينة مباشرة له.",
  },
  {
    title: "الكشف والتعقب الكائناتي",
    description: "استخدام نموذج YOLOX لاكتشاف الأشخاص وتتبعهم عبر إطارات الفيديو باستخدام BYTETracker.",
  },
  {
    title: "إحصاءات الحشود والرسوم",
    description: "حساب الكثافة الزمنية للحشود وعرض منحنى كثافة الأشخاص مع تراكب الفيديو المعالج.",
  },
];

function DensityChart({ records }: { records: CrowdRecord[] }) {
  const sampled = useMemo(() => {
    if (!records || records.length === 0) return [];
    if (records.length <= 80) return records;
    const step = Math.ceil(records.length / 80);
    const res = [];
    for (let i = 0; i < records.length; i += step) {
      res.push(records[i]);
    }
    return res;
  }, [records]);

  const maxVal = useMemo(() => {
    if (sampled.length === 0) return 1;
    return Math.max(...sampled.map((r) => r.count), 1);
  }, [sampled]);

  const width = 600;
  const height = 180;
  const padding = 30;

  const points = useMemo(() => {
    if (sampled.length === 0) return [];
    return sampled.map((r, i) => {
      const x = padding + (i / (sampled.length - 1)) * (width - 2 * padding);
      const y = height - padding - (r.count / maxVal) * (height - 2 * padding);
      return { x, y, count: r.count, time: r.timestamp };
    });
  }, [sampled, maxVal]);

  const pathD = useMemo(() => {
    return points.reduce((acc, p, i) => {
      return acc + `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`;
    }, "");
  }, [points]);

  const areaD = useMemo(() => {
    if (points.length === 0) return "";
    return `${pathD} L ${points[points.length - 1].x} ${height - padding} L ${points[0].x} ${height - padding} Z`;
  }, [points, pathD]);

  if (!records || records.length === 0) {
    return null;
  }

  return (
    <div className="density-chart-wrapper">
      <svg viewBox={`0 0 ${width} ${height}`} className="density-chart-svg">
        <defs>
          <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#00f0ff" stopOpacity="0.4" />
            <stop offset="100%" stopColor="#00f0ff" stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {/* Grid lines */}
        <line x1={padding} y1={height - padding} x2={width - padding} y2={height - padding} stroke="#333" strokeWidth="1.5" />
        <line x1={padding} y1={padding} x2={width - padding} y2={padding} stroke="#222" strokeDasharray="4 4" />
        <line x1={padding} y1={(height) / 2} x2={width - padding} y2={(height) / 2} stroke="#222" strokeDasharray="4 4" />

        {/* Gradient Area */}
        {areaD && <path d={areaD} fill="url(#areaGrad)" />}

        {/* Path Line */}
        {pathD && <path d={pathD} fill="none" stroke="#00f0ff" strokeWidth="3" />}

        {/* Peak dots */}
        {points.map((p, i) => {
          const isPeak = p.count === maxVal;
          const isSampledDot = i % Math.max(1, Math.floor(points.length / 8)) === 0 && p.count > 0;
          if (isPeak || isSampledDot) {
            return (
              <g key={i}>
                <circle cx={p.x} cy={p.y} r={isPeak ? "5" : "3.5"} fill={isPeak ? "#55f6e9" : "#00f0ff"} stroke="#fff" strokeWidth="1" />
                <text x={p.x} y={p.y - 10} fill="#fff" fontSize="9" fontWeight={isPeak ? "bold" : "normal"} textAnchor="middle">
                  {p.count} ({p.time.toFixed(0)}ث)
                </text>
              </g>
            );
          }
          return null;
        })}

        {/* Axis Labels */}
        <text x={padding - 8} y={padding + 4} fill="#888" fontSize="9" textAnchor="end">{maxVal}</text>
        <text x={padding - 8} y={height - padding + 4} fill="#888" fontSize="9" textAnchor="end">0</text>
        <text x={width / 2} y={height - 6} fill="#aaa" fontSize="10" textAnchor="middle">زمن الفيديو (ثواني)</text>
      </svg>
    </div>
  );
}

export function CrowdCountingStudio() {
  const [studioMode, setStudioMode] = useState<"recorded" | "live">("recorded");

  // Recorded mode states
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sourcePreviewUrl, setSourcePreviewUrl] = useState<string | null>(null);
  const [playbackError, setPlaybackError] = useState<string | null>(null);
  const { showToast } = useToast();
  const { run, loading, error, result } = useCrowdCountUpload();

  const [isDragOver, setIsDragOver] = useState(false);

  const prevResultRef = useRef<string | null>(null);
  const prevErrorRef = useRef<string | null>(null);
  const progressTimerRef = useRef<NodeJS.Timeout | null>(null);

  // Show toast when result or error changes
  useEffect(() => {
    if (result && prevResultRef.current !== result.video_name) {
      prevResultRef.current = result.video_name;
      showToast("اكتمل تحليل الحشود بنجاح! 📊", "success");
    }
  }, [result, showToast]);

  useEffect(() => {
    if (error && prevErrorRef.current !== error) {
      prevErrorRef.current = error;
      showToast(error, "error");
    }
  }, [error, showToast]);

  // Live mode states
  // Progress bar state for recorded mode
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState("");

  // Live count polling
  const [liveCount, setLiveCount] = useState(0);
  const [liveMaxCount, setLiveMaxCount] = useState(0);
  const [liveUniqueCount, setLiveUniqueCount] = useState(0);
  const [liveStartTime, setLiveStartTime] = useState<number>(0);
  const [capacityThreshold, setCapacityThreshold] = useState<string>("");
  const [capacityAlertTriggered, setCapacityAlertTriggered] = useState(false);
  const capacityAlertRef = useRef(false);
  const { addAlert, removeActiveAlertByThreshold } = useCrowdAlerts();

  const [liveSource, setLiveSource] = useState<string>("0");
  const [isLiveStreaming, setIsLiveStreaming] = useState<boolean>(false);
  const liveStreamTsRef = useRef<number>(0);

  // Assigned cameras
  const [assignedCameras, setAssignedCameras] = useState<CameraData[]>([]);
  const [selectedCameras, setSelectedCameras] = useState<string[]>([]);
  const [camerasLoading, setCamerasLoading] = useState(true);

  // Inline camera management
  const [showAddCamera, setShowAddCamera] = useState(false);
  const [newCamName, setNewCamName] = useState("");
  const [newCamLocation, setNewCamLocation] = useState("");
  const [newCamRtsp, setNewCamRtsp] = useState("");
  const [newCamType, setNewCamType] = useState("rtsp");
  const [addCamLoading, setAddCamLoading] = useState(false);
  const [testingCameraId, setTestingCameraId] = useState<string | null>(null);

  // Edit camera state
  const [editingCamera, setEditingCamera] = useState<CameraData | null>(null);
  const [editCamName, setEditCamName] = useState("");
  const [editCamLocation, setEditCamLocation] = useState("");
  const [editCamRtsp, setEditCamRtsp] = useState("");
  const [editCamType, setEditCamType] = useState("rtsp");
  const [editCamLoading, setEditCamLoading] = useState(false);

  const fetchAssignedCameras = useCallback(async () => {
    try {
      const cameras = await listCameras();
      setAssignedCameras(cameras);
    } catch {
      // silent
    } finally {
      setCamerasLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAssignedCameras();
  }, [fetchAssignedCameras]);

  async function handleAddCamera() {
    if (!newCamName.trim()) return;
    setAddCamLoading(true);
    try {
      await createCamera({
        name: newCamName.trim(),
        location: newCamLocation.trim() || undefined,
        rtsp_url: newCamRtsp.trim() || undefined,
        camera_type: newCamType as CameraData["camera_type"],
      });
      setNewCamName("");
      setNewCamLocation("");
      setNewCamRtsp("");
      setShowAddCamera(false);
      showToast("تمت إضافة الكاميرا بنجاح!", "success");
      await fetchAssignedCameras();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "فشل إضافة الكاميرا", "error");
    } finally {
      setAddCamLoading(false);
    }
  }

  async function handleDeleteCamera(cameraId: string, name: string) {
    if (!confirm(`هل أنت متأكد من حذف الكاميرا "${name}"؟`)) return;
    try {
      await deleteCamera(cameraId);
      showToast("تم حذف الكاميرا", "success");
      await fetchAssignedCameras();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "فشل حذف الكاميرا", "error");
    }
  }

  function startEditCamera(cam: CameraData) {
    setEditingCamera(cam);
    setEditCamName(cam.name);
    setEditCamLocation(cam.location || "");
    setEditCamRtsp(cam.rtsp_url || "");
    setEditCamType(cam.camera_type);
  }

  async function handleSaveEditCamera() {
    if (!editingCamera || !editCamName.trim()) return;
    setEditCamLoading(true);
    try {
      await updateCamera(editingCamera.id, {
        name: editCamName.trim(),
        location: editCamLocation.trim() || null,
        rtsp_url: editCamRtsp.trim() || null,
        camera_type: editCamType,
      });
      setEditingCamera(null);
      showToast("تم تعديل الكاميرا بنجاح!", "success");
      await fetchAssignedCameras();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "فشل تعديل الكاميرا", "error");
    } finally {
      setEditCamLoading(false);
    }
  }

  async function handleTestConnection(cameraId: string) {
    setTestingCameraId(cameraId);
    try {
      const updated = await testCameraConnection(cameraId);
      if (updated.status === "online") {
        showToast("✅ الكاميرا متصلة بنجاح!", "success");
      } else {
        showToast(`⚠️ حالة الكاميرا: ${updated.status}`, "error");
      }
      await fetchAssignedCameras();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "فشل اختبار الاتصال", "error");
    } finally {
      setTestingCameraId(null);
    }
  }

  const annotatedVideoUrl = useMemo(
    () => toAbsoluteMediaUrl(result?.annotated_video_url),
    [result?.annotated_video_url],
  );

  const sourceVideoUrl = useMemo(() => {
    if (sourcePreviewUrl) {
      return sourcePreviewUrl;
    }
    return toAbsoluteMediaUrl(result?.source_video_url);
  }, [result?.source_video_url, sourcePreviewUrl]);

  function onDragOver(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    setIsDragOver(true);
  }

  function onDragLeave(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    setIsDragOver(false);
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    setIsDragOver(false);
    const file = event.dataTransfer?.files?.[0] ?? null;
    if (file) {
      setSelectedFile(file);
      setPlaybackError(null);
      setSourcePreviewUrl(URL.createObjectURL(file));
    }
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setPlaybackError(null);

    if (file) {
      setSourcePreviewUrl(URL.createObjectURL(file));
    } else {
      setSourcePreviewUrl(null);
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile) {
      return;
    }

    setPlaybackError(null);
    setProgress(0);
    setStage("جارٍ رفع الملف والمعالجة...");

    // Clear any previous timer first
    if (progressTimerRef.current) clearInterval(progressTimerRef.current);

    // Simulate progress steps for the sync upload
    progressTimerRef.current = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 90) {
          if (progressTimerRef.current) clearInterval(progressTimerRef.current);
          progressTimerRef.current = null;
          return 90;
        }
        return prev + 5;
      });
    }, 800);

    try {
      await run(selectedFile);
    } finally {
      if (progressTimerRef.current) clearInterval(progressTimerRef.current);
      progressTimerRef.current = null;
      setProgress(100);
      setStage("اكتمل!");
    }
  }



  // Encode liveSource for use in query parameters (handles @, &, etc. in RTSP URLs)
  const encodedSource = encodeURIComponent(liveSource);

  async function handleLiveToggle() {
    if (isLiveStreaming) {
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
      try {
        await fetch(`${API_BASE_URL}/ai/crowd-count/live/stop?source=${encodedSource}`, { method: "POST" });
      } catch (err) {
        console.error("Failed to stop live stream explicitly", err);
      }
      setIsLiveStreaming(false);
      setLiveCount(0);
      setLiveMaxCount(0);
      setLiveUniqueCount(0);
      setCapacityAlertTriggered(false);
      capacityAlertRef.current = false;
    } else {
      liveStreamTsRef.current = Date.now();
      setLiveStartTime(Date.now());
      setCapacityAlertTriggered(false);
      capacityAlertRef.current = false;
      setIsLiveStreaming(true);
    }
  }

  function toggleCameraSelection(cameraId: string) {
    setSelectedCameras((prev) => {
      const next = prev.includes(cameraId)
        ? prev.filter((id) => id !== cameraId)
        : [...prev, cameraId];
      // Auto-fill liveSource from the last selected camera
      if (next.length > 0) {
        const lastSelected = assignedCameras.find((c) => c.id === next[next.length - 1]);
        if (lastSelected?.rtsp_url) {
          setLiveSource(lastSelected.rtsp_url);
        }
      }
      return next;
    });
  }

  function selectAllCameras() {
    setSelectedCameras(assignedCameras.map((c) => c.id));
  }

  function deselectAllCameras() {
    setSelectedCameras([]);
  }

  // Poll live count from backend when streaming
  useEffect(() => {
    if (!isLiveStreaming) return;

    const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

    const poll = setInterval(async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/ai/crowd-count/live/count?source=${encodedSource}`);
        if (res.ok) {
          const data = await res.json();
          const count = data.count ?? 0;
          setLiveCount(count);
          setLiveMaxCount(data.max_count ?? 0);
          setLiveUniqueCount(data.unique_count ?? 0);

          // Capacity threshold alert (use ref to avoid recreating interval)
          const threshold = parseInt(capacityThreshold, 10);
          if (threshold > 0 && count >= threshold && !capacityAlertRef.current) {
            capacityAlertRef.current = true;
            setCapacityAlertTriggered(true);
            addAlert({
              count,
              threshold,
              maxCount: data.max_count ?? 0,
              uniqueCount: data.unique_count ?? 0,
              source: liveSource,
            });
            showToast(
              `⚠️ تنبيه حشد: العدد ${count} تجاوز الحد الأقصى ${threshold}!`,
              "error"
            );
          } else if (threshold > 0 && count < threshold && capacityAlertRef.current) {
            capacityAlertRef.current = false;
            setCapacityAlertTriggered(false);
            removeActiveAlertByThreshold(threshold, liveSource);
          }
        }
      } catch {
        // silently fail — the stream might not be ready yet
      }
    }, 3000);

    return () => clearInterval(poll);
  }, [isLiveStreaming, encodedSource, capacityThreshold, addAlert, removeActiveAlertByThreshold, liveSource]);

  // Defensive cleanup to turn off the webcam instantly if the page is closed or navigated away
  useEffect(() => {
    return () => {
      if (isLiveStreaming) {
        const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
        fetch(`${API_BASE_URL}/ai/crowd-count/live/stop?source=${encodedSource}`, {
          method: "POST",
          keepalive: true
        }).catch(err => console.error("Webcam unmount cleanup failed", err));
      }
    };
  }, [isLiveStreaming, encodedSource]);

  return (
    <div className="studio-container">
      {/* Mode Segmented Toggle */}
      <div className="mode-toggle-row">
        <button
          type="button"
          onClick={() => {
            setStudioMode("recorded");
            setIsLiveStreaming(false);
          }}
          className={`mode-btn ${studioMode === "recorded" ? "mode-btn--active" : ""}`}
        >
          تسجيل فيديو للتحليل
        </button>
        <button
          type="button"
          onClick={() => {
            setStudioMode("live");
          }}
          className={`mode-btn ${studioMode === "live" ? "mode-btn--active" : ""}`}
        >
          بث كاميرا مباشر
        </button>
      </div>

      <div className="studio-grid-modern">
        <section className="studio-surface">
          {studioMode === "recorded" ? (
            <div className="studio-block">
              <div className="studio-block__head">
                <div>
                  <p className="section-kicker">رفع الفيديو</p>
                  <h2>ارفع الفيديو لحساب الحشود وتتبع الأشخاص</h2>
                </div>
                <span className="status-badge">
                  {loading ? "جارٍ المعالجة" : "جاهز"}
                </span>
              </div>

              <form onSubmit={onSubmit} className="studio-form">
                <label
                  className={`upload-field ${isDragOver ? "upload-field--drag-over" : ""} ${selectedFile ? "upload-field--selected" : ""}`}
                  htmlFor="crowd-video-upload"
                  onDragOver={onDragOver}
                  onDragLeave={onDragLeave}
                  onDrop={onDrop}
                >
                  <input
                    id="crowd-video-upload"
                    type="file"
                    accept="video/mp4,video/avi,video/quicktime,video/x-matroska,video/*"
                    onChange={onFileChange}
                  />
                  <div className="upload-orb upload-orb--crowd">C</div>
                  <strong>اسحب ملف الفيديو الخاص بالمراقبة هنا</strong>
                  <p className="upload-note">
                    سيتولى نموذج YOLOX المدرب تتبع الأشخاص باستخدام ByteTracker وحساب الكثافة اللحظية على طول الفيديو.
                  </p>
                </label>

                {selectedFile ? (
                  <div className="upload-file-card">
                    <span className="helper-copy">الملف المختار</span>
                    <strong>{selectedFile.name}</strong>
                    <span className="helper-copy">
                      الحجم التقريبي: {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
                    </span>
                  </div>
                ) : null}

                <button
                  type="submit"
                  className="upload-button upload-button--crowd"
                  disabled={!selectedFile || loading}
                >
                  {loading ? "جاري تتبع الحشود والعد..." : "ابدأ تحليل الحشود"}
                </button>
              </form>

              {error ? <div className="studio-alert studio-alert-error">{error}</div> : null}

              {/* ── Progress bar ── */}
              {loading || progress > 0 ? (
                <div className="progress-shell" style={{ marginTop: "16px" }}>
                  <div className="progress-label">
                    <span>{stage || "جارٍ المعالجة..."}</span>
                    <span>{progress}%</span>
                  </div>
                  <div className="progress-bar">
                    <div
                      className="progress-fill"
                      style={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
                    />
                  </div>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="studio-block">
              <div className="studio-block__head">
                <div>
                  <p className="section-kicker">تحكم البث المباشر</p>
                  <h2>تغذية كاميرا الويب أو كاميرا مراقبة IP</h2>
                </div>
                <span className={`status-badge ${isLiveStreaming ? "status-badge--live" : "status-badge--off"}`}>
                  {isLiveStreaming ? "بث حي" : "متوقف"}
                </span>
              </div>

              <div className="live-input-group">
                <div className="live-input-field">
                  {/* ── Inline Camera Management ── */}
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                    <label className="live-input-label" style={{ margin: 0 }}>
                      كاميراتي ({assignedCameras.length})
                    </label>
                    <button
                      type="button"
                      onClick={() => setShowAddCamera(!showAddCamera)}
                      className="meta-chip"
                      style={{ cursor: "pointer", fontSize: "0.8rem", padding: "4px 12px", minHeight: "auto" }}
                    >
                      {showAddCamera ? "إلغاء" : "+ إضافة كاميرا"}
                    </button>
                  </div>

                  {/* Edit Camera Form (modal-like) */}
                  {editingCamera && (
                    <div className="dash-form" style={{ marginBottom: 12, border: "1px solid rgba(76,163,255,0.3)", borderRadius: 8, padding: 12 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                        <strong style={{ color: "var(--accent-cyan)" }}>✏️ تعديل الكاميرا: {editingCamera.name}</strong>
                        <button
                          type="button"
                          onClick={() => setEditingCamera(null)}
                          style={{ background: "none", border: "none", color: "var(--text-soft)", cursor: "pointer", fontSize: "1.2rem" }}
                        >✕</button>
                      </div>
                      <div className="dash-form__grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
                        <div className="auth-field">
                          <label>اسم الكاميرا *</label>
                          <input
                            type="text"
                            value={editCamName}
                            onChange={(e) => setEditCamName(e.target.value)}
                          />
                        </div>
                        <div className="auth-field">
                          <label>الموقع</label>
                          <input
                            type="text"
                            value={editCamLocation}
                            onChange={(e) => setEditCamLocation(e.target.value)}
                          />
                        </div>
                        <div className="auth-field">
                          <label>رابط RTSP</label>
                          <input
                            type="text"
                            value={editCamRtsp}
                            onChange={(e) => setEditCamRtsp(e.target.value)}
                            placeholder="rtsp://192.168.1.100:554/stream"
                          />
                        </div>
                        <div className="auth-field">
                          <label>النوع</label>
                          <select
                            value={editCamType}
                            onChange={(e) => setEditCamType(e.target.value)}
                          >
                            <option value="rtsp">RTSP</option>
                            <option value="ip">IP Camera</option>
                            <option value="usb">USB</option>
                            <option value="file">ملف</option>
                          </select>
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                        <button
                          type="button"
                          onClick={handleSaveEditCamera}
                          disabled={!editCamName.trim() || editCamLoading}
                          className="auth-submit primary-cta"
                          style={{ flex: 1 }}
                        >
                          {editCamLoading ? "جارٍ الحفظ..." : "💾 حفظ التعديلات"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingCamera(null)}
                          className="meta-chip"
                          style={{ padding: "8px 16px" }}
                        >
                          إلغاء
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Add Camera Form (collapsible) */}
                  {showAddCamera && (
                    <div className="dash-form" style={{ marginBottom: 12 }}>
                      <div className="dash-form__grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
                        <div className="auth-field">
                          <label>اسم الكاميرا *</label>
                          <input
                            type="text"
                            placeholder="المدخل الرئيسي"
                            value={newCamName}
                            onChange={(e) => setNewCamName(e.target.value)}
                          />
                        </div>
                        <div className="auth-field">
                          <label>الموقع</label>
                          <input
                            type="text"
                            placeholder="المدخل الشمالي"
                            value={newCamLocation}
                            onChange={(e) => setNewCamLocation(e.target.value)}
                          />
                        </div>
                        <div className="auth-field">
                          <label>رابط RTSP</label>
                          <input
                            type="text"
                            placeholder="rtsp://192.168.1.100:554/stream"
                            value={newCamRtsp}
                            onChange={(e) => setNewCamRtsp(e.target.value)}
                          />
                        </div>
                        <div className="auth-field">
                          <label>النوع</label>
                          <select
                            value={newCamType}
                            onChange={(e) => setNewCamType(e.target.value)}
                          >
                            <option value="rtsp">RTSP</option>
                            <option value="ip">IP Camera</option>
                            <option value="usb">USB</option>
                            <option value="file">ملف</option>
                          </select>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={handleAddCamera}
                        disabled={!newCamName.trim() || addCamLoading}
                        className="auth-submit primary-cta"
                        style={{ marginTop: 12 }}
                      >
                        {addCamLoading ? "جارٍ الإضافة..." : "حفظ الكاميرا"}
                      </button>
                    </div>
                  )}

                  {camerasLoading ? (
                    <p className="live-input-hint">جاري تحميل الكاميرات...</p>
                  ) : assignedCameras.length === 0 ? (
                    <p className="live-input-hint">
                      لا توجد كاميرات بعد. أضف كاميرا جديدة للبدء.
                    </p>
                  ) : (
                    <>
                      <div className="camera-select-actions">
                        <button type="button" className="meta-chip" onClick={selectAllCameras}>تحديد الكل</button>
                        <button type="button" className="meta-chip" onClick={deselectAllCameras}>إلغاء التحديد</button>
                        <span className="meta-chip">{selectedCameras.length} / {assignedCameras.length} محددة</span>
                      </div>
                      <div className="camera-select-list">
                        {assignedCameras.map((cam) => (
                          <label key={cam.id} className={`camera-select-item ${selectedCameras.includes(cam.id) ? "camera-select-item--active" : ""}`}>
                            <input
                              type="checkbox"
                              checked={selectedCameras.includes(cam.id)}
                              onChange={() => toggleCameraSelection(cam.id)}
                            />
                            <div>
                              <strong>{cam.name}</strong>
                              {cam.location && <span className="camera-select-location">{cam.location}</span>}
                              {cam.rtsp_url && <span className="camera-select-url">{cam.rtsp_url.slice(0, 50)}...</span>}
                            </div>
                            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                              <span className={`camera-select-status camera-select-status--${cam.status}`}>{cam.status}</span>
                              <button
                                type="button"
                                onClick={(e) => { e.preventDefault(); e.stopPropagation(); handleTestConnection(cam.id); }}
                                className="cam-test-btn"
                                disabled={testingCameraId === cam.id}
                                title="اختبار الاتصال"
                              >
                                {testingCameraId === cam.id ? "..." : "اختبار"}
                              </button>
                              <button
                                type="button"
                                onClick={(e) => { e.preventDefault(); e.stopPropagation(); startEditCamera(cam); }}
                                className="cam-edit-btn"
                                title="تعديل الكاميرا"
                              >
                                تعديل
                              </button>
                              <button
                                type="button"
                                onClick={(e) => { e.preventDefault(); e.stopPropagation(); handleDeleteCamera(cam.id, cam.name); }}
                                className="cam-delete-btn"
                                title="حذف الكاميرا"
                              >
                                حذف
                              </button>
                            </div>
                          </label>
                        ))}
                      </div>
                    </>
                  )}
                  <div style={{ marginTop: 12 }}>
                    <label className="live-input-label">
                      مصدر يدوي (رقم الكاميرا أو رابط RTSP)
                    </label>
                    <input
                      type="text"
                      value={liveSource}
                      onChange={(e) => setLiveSource(e.target.value)}
                      placeholder="أدخل 0 للويبكام أو ضع رابط RTSP"
                      className="live-input"
                    />
                    <p className="live-input-hint">
                      يمكنك استخدام مصدر يدوي بجانب الكاميرات المعينة.
                    </p>
                  </div>
                  <div style={{ marginTop: 12, padding: "12px", background: "rgba(255,255,255,0.03)", borderRadius: 8, border: "1px solid rgba(255,255,255,0.06)" }}>
                    <label className="live-input-label" style={{ display: "block", marginBottom: 8 }}>
                      🚨 سعة المنطقة (حد أقصى للأشخاص)
                    </label>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: 8, alignItems: "center" }}>
                      <input
                        type="number"
                        min="1"
                        value={capacityThreshold}
                        onChange={(e) => {
                          setCapacityThreshold(e.target.value);
                          setCapacityAlertTriggered(false);
                          capacityAlertRef.current = false;
                        }}
                        placeholder="50"
                        className="live-input"
                        style={{ width: "100%", boxSizing: "border-box" }}
                      />
                      {capacityThreshold && parseInt(capacityThreshold, 10) > 0 && (
                        <span
                          className="meta-chip"
                          style={{
                            whiteSpace: "nowrap",
                            background: capacityAlertTriggered ? "rgba(239,68,68,0.15)" : "rgba(34,197,94,0.15)",
                            color: capacityAlertTriggered ? "#ef4444" : "#22c55e",
                            border: `1px solid ${capacityAlertTriggered ? "rgba(239,68,68,0.3)" : "rgba(34,197,94,0.3)"}`,
                          }}
                        >
                          {capacityAlertTriggered ? "⚠️ تجاوز" : "✅ آمن"}
                        </span>
                      )}
                    </div>
                    <p className="live-input-hint" style={{ marginTop: 8, marginBottom: 0 }}>
                      عند تجاوز هذا العدد سيظهر تنبيه فوري مع الإحصائيات.
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleLiveToggle}
                  className={`upload-button ${isLiveStreaming ? "upload-button--stop" : "upload-button--crowd"}`}
                >
                  {isLiveStreaming ? "إيقاف البث المباشر" : "تشغيل البث وتتبع الكثافة"}
                </button>
              </div>
            </div>
          )}

          <div className="studio-block">
            <div className="studio-block__head">
              <div>
                <p className="section-kicker">خطوات الخوارزمية</p>
                <h2>خطوات معالجة عد الحشود</h2>
              </div>
            </div>

            <div className="step-stack">
              {steps.map((step, index) => (
                <div
                  key={step.title}
                  className={`step-item ${loading || isLiveStreaming ? "is-active" : ""}`}
                >
                  <span className="step-pulse step-pulse--pink">{index + 1}</span>
                  <div>
                    <strong>{step.title}</strong>
                    <p>{step.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="studio-results">
          {studioMode === "recorded" ? (
            <>
              <div className="video-stack-modern">
                <article className="video-stage">
                  <div className="video-stage__head">
                    <div>
                      <p className="section-kicker">الأصلي</p>
                      <h3>الفيديو الأصلي للمراقبة</h3>
                    </div>
                    <span className="video-meta">
                      {selectedFile ? "جاهز للمعاينة" : "بانتظار إدخال"}
                    </span>
                  </div>

                  {sourceVideoUrl ? (
                    <>
                      <video
                        key={sourceVideoUrl}
                        controls
                        preload="metadata"
                        className="video-frame-modern"
                      >
                        <source src={sourceVideoUrl} type="video/mp4" />
                      </video>
                      <div className="video-link-row">
                        <a
                          href={sourceVideoUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="result-link"
                        >
                          فتح الفيديو الأصلي مباشرة
                        </a>
                      </div>
                      <p className="video-caption">
                        الفيديو الأصلي المرفوع قبل تطبيق محرك الذكاء الاصطناعي والتتبع.
                      </p>
                    </>
                  ) : (
                    <div className="studio-empty">
                      <div>
                        <strong>لا توجد معاينة بعد</strong>
                        <p>ارفع مقطع الفيديو الخاص بك لعرضه هنا.</p>
                      </div>
                    </div>
                  )}
                </article>

                <article className="video-stage">
                  <div className="video-stage__head">
                    <div>
                      <p className="section-kicker">معالج + متتبع</p>
                      <h3>الفيديو المعالج وتتبع الحشود</h3>
                    </div>
                    <span className="video-meta">
                      {result ? "اكتمل التتبع" : "لم يتم التحليل بعد"}
                    </span>
                  </div>

                  {loading ? (
                    <div className="loading-stage">
                      <div className="loading-ring loading-ring--pink" />
                      <strong>يتم الآن الكشف عن الأشخاص وتتبعهم ورسم الإحصاءات</strong>
                      <p>تستغرق هذه الخطوة بضع ثوانٍ لمعالجة كل الإطارات.</p>
                    </div>
                  ) : annotatedVideoUrl ? (
                    <>
                      <video
                        key={annotatedVideoUrl}
                        controls
                        preload="metadata"
                        className="video-frame-modern"
                        onError={() =>
                          setPlaybackError(
                            "تعذر تشغيل الفيديو داخل المتصفح. يمكنك فتحه بشكل مستقل باستخدام الرابط بالأسفل.",
                          )
                        }
                      >
                        <source src={annotatedVideoUrl} type="video/mp4" />
                      </video>
                      <p className="video-caption">
                        فيديو الإخراج مع تراكب الصناديق المحيطة بـ YOLOX ومعرفات التتبع من ByteTracker وعدد الكثافة اللحظي.
                      </p>
                      <div className="video-link-row">
                        <a
                          href={annotatedVideoUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="result-link result-link--cyan"
                        >
                          فتح الفيديو المعالج مباشرة
                        </a>
                      </div>
                      {playbackError ? (
                        <div className="studio-alert studio-alert-error">
                          {playbackError}
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <div className="studio-empty">
                      <div>
                        <strong>الفيديو المحلل سيظهر هنا</strong>
                        <p>
                          بمجرد اكتمال العملية بنجاح، ستجد إخراج التتبع وتراكب الحشود التفاعلي جاهزاً للتشغيل.
                        </p>
                      </div>
                    </div>
                  )}
                </article>
              </div>

              <div className="result-stats result-stats--2col">
                <article className="stat-card stat-card--pink">
                  <span>أعلى كثافة حشود</span>
                  <strong>{result?.max_count ?? 0} شخص</strong>
                </article>
                <article className="stat-card stat-card--cyan">
                  <span>متوسط الحشود</span>
                  <strong>{result?.avg_count ?? 0} شخص</strong>
                </article>
              </div>

              {result?.crowd_records && result.crowd_records.length > 0 ? (
                <div className="studio-block">
                  <div className="timeline-head">
                    <div>
                      <p className="section-kicker">منحنى الكثافة</p>
                      <h2>منحنى التغير الزمني لكثافة الحشود</h2>
                    </div>
                  </div>
                  <DensityChart records={result.crowd_records} />
                </div>
              ) : null}
            </>
          ) : (
            <div className="video-stack-modern video-stack-modern--single">
              <article className="video-stage video-stage--full">
                <div className="video-stage__head">
                  <div>
                    <p className="section-kicker">البث الحي</p>
                    <h3>بث الكاميرا المحلل مباشرة</h3>
                  </div>
                  <span className={`status-badge ${isLiveStreaming ? "status-badge--live" : "status-badge--off"}`}>
                    {isLiveStreaming ? "بث حي نشط" : "متوقف"}
                  </span>
                </div>

                {isLiveStreaming ? (
                  <div className="live-stream-container">
                    <div className="live-stream-badge-row">
                      <LiveCountBadge
                        count={liveCount}
                        isLive={true}
                        label="الأشخاص الآن"
                      />
                      <span className="meta-chip live-meta-chip-cyan">نموذج تتبع فوري</span>
                    </div>
                    <img
                      key={liveStreamTsRef.current}
                      src={`${toAbsoluteMediaUrl("/ai/crowd-count/live")}?source=${encodedSource}&t=${liveStreamTsRef.current}`}
                      className="video-frame-modern live-stream-frame"
                      alt="Live Tracked Feed"
                    />
                    <div className="live-stream-actions">
                      <span className="meta-chip live-meta-chip-pink">أوزان MOT17 YOLOX</span>
                    </div>
                  </div>
                ) : (
                  <div className="studio-empty studio-empty--tall">
                    <div>
                      <strong>البث المباشر غير مفعل</strong>
                      <p>قم بضبط مصدر التغذية في اليسار، ثم اضغط على "تشغيل البث وتتبع الكثافة" لبدء المعالجة الحية الفورية.</p>
                    </div>
                  </div>
                )}
              </article>
            </div>
          )}

          <div className="studio-block">
            <div className="timeline-head">
              <div>
                <p className="section-kicker">معلومات وإحصائيات</p>
                <h2>معلومات وتوقيت معالجة الفيديو</h2>
              </div>
            </div>

            {studioMode === "live" ? (
              <div className="timeline-stack">
                <div className="timeline-row">
                  <span>1</span>
                  <div>
                    <strong>العدد الحالي</strong>
                    <p style={{ fontSize: "1.5rem", fontWeight: 700, color: "var(--accent-cyan)", margin: 0 }}>
                      {liveCount} شخص
                    </p>
                  </div>
                </div>
                <div className="timeline-row">
                  <span>2</span>
                  <div>
                    <strong>أعلى عدد مسجل</strong>
                    <p>{liveMaxCount} شخص</p>
                  </div>
                </div>
                <div className="timeline-row">
                  <span>3</span>
                  <div>
                    <strong>أشخاص فريدون (تتبع)</strong>
                    <p>{liveUniqueCount} شخص</p>
                  </div>
                </div>
                {capacityThreshold && parseInt(capacityThreshold, 10) > 0 && (
                  <div className="timeline-row">
                    <span>4</span>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      <strong>سعة المنطقة / التنبيه</strong>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'nowrap' }}>
                        <span style={{ fontSize: '0.95rem' }}>الحد: {capacityThreshold} شخص</span>
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                            padding: '2px 10px',
                            borderRadius: 20,
                            fontSize: '0.85rem',
                            fontWeight: 600,
                            whiteSpace: 'nowrap',
                            background: capacityAlertTriggered ? 'rgba(239,68,68,0.15)' : 'rgba(34,197,94,0.15)',
                            color: capacityAlertTriggered ? '#ef4444' : '#22c55e',
                            border: `1px solid ${capacityAlertTriggered ? 'rgba(239,68,68,0.3)' : 'rgba(34,197,94,0.3)'}`,
                          }}
                        >
                          {capacityAlertTriggered ? 'تجاوز' : 'ضمن الحد'}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
                {liveStartTime > 0 && (
                  <div className="timeline-row">
                    <span>5</span>
                    <div>
                      <strong>مدة البث</strong>
                      <p>{Math.floor((Date.now() - liveStartTime) / 60000)} دقيقة</p>
                    </div>
                  </div>
                )}
              </div>
            ) : result && studioMode === "recorded" ? (
              <div className="timeline-stack">
                <div className="timeline-row">
                  <span>1</span>
                  <div>
                    <strong>اسم ملف الجلسة</strong>
                    <p>{result.video_name}</p>
                  </div>
                </div>
                <div className="timeline-row">
                  <span>2</span>
                  <div>
                    <strong>إجمالي إطارات المعالجة</strong>
                    <p>{result.total_frames} إطار ({result.fps?.toFixed(1) ?? "30"} إطار/ثانية)</p>
                  </div>
                </div>
                <div className="timeline-row">
                  <span>3</span>
                  <div>
                    <strong>زمن التنفيذ الفعلي</strong>
                    <p>{result.processing_time_sec} ثانية</p>
                  </div>
                </div>
              </div>
            ) : (
              <div className="studio-empty">
                <div>
                  <strong>{studioMode === "recorded" ? "بانتظار التحليل" : "وضع البث المباشر"}</strong>
                  <p>
                    {studioMode === "recorded"
                      ? "بعد إنهاء تحليل مقطع الفيديو سيتم عرض تفاصيل وإحصاءات الأداء والقياسات الزمنية للمعالجة."
                      : "في وضع البث المباشر، تُعرض النتائج وتراكب العدّ لحظياً مباشرةً فوق بث الفيديو المباشر."}
                  </p>
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
