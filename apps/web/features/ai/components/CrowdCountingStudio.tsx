"use client";

import { useMemo, useState, useEffect, type ChangeEvent, type FormEvent } from "react";

import { toAbsoluteMediaUrl, type CrowdRecord } from "../api";
import { useCrowdCountUpload } from "../hooks";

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
    <div className="density-chart-wrapper" style={{ direction: "ltr", margin: "20px 0" }}>
      <svg viewBox={`0 0 ${width} ${height}`} className="density-chart-svg" style={{ width: "100%", height: "auto" }}>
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
                <circle cx={p.x} cy={p.y} r={isPeak ? "5" : "3.5"} fill={isPeak ? "#ff007f" : "#00f0ff"} stroke="#fff" strokeWidth="1" />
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
  const { run, loading, error, result } = useCrowdCountUpload();

  // Live mode states
  const [liveSource, setLiveSource] = useState<string>("0");
  const [isLiveStreaming, setIsLiveStreaming] = useState<boolean>(false);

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
    await run(selectedFile);
  }

  async function handleLiveToggle() {
    if (isLiveStreaming) {
      const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
      try {
        await fetch(`${API_BASE_URL}/ai/crowd-count/live/stop?source=${liveSource}`, { method: "POST" });
      } catch (err) {
        console.error("Failed to stop live stream explicitly", err);
      }
      setIsLiveStreaming(false);
    } else {
      setIsLiveStreaming(true);
    }
  }

  // Defensive cleanup to turn off the webcam instantly if the page is closed or navigated away
  useEffect(() => {
    return () => {
      if (isLiveStreaming) {
        const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
        fetch(`${API_BASE_URL}/ai/crowd-count/live/stop?source=${liveSource}`, {
          method: "POST",
          keepalive: true
        }).catch(err => console.error("Webcam unmount cleanup failed", err));
      }
    };
  }, [isLiveStreaming, liveSource]);

  return (
    <div className="studio-container" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      {/* Mode Segmented Toggle */}
      <div 
        className="mode-toggle-row" 
        style={{ 
          display: "flex", 
          gap: "15px", 
          marginBottom: "10px", 
          borderBottom: "1px solid #222", 
          paddingBottom: "15px",
          flexWrap: "wrap"
        }}
      >
        <button
          type="button"
          onClick={() => {
            setStudioMode("recorded");
            setIsLiveStreaming(false);
          }}
          className={`mode-btn`}
          style={{
            padding: "12px 24px",
            borderRadius: "8px",
            background: studioMode === "recorded" ? "linear-gradient(135deg, #00f0ff, #ff007f)" : "#111",
            color: "#fff",
            border: studioMode === "recorded" ? "none" : "1px solid #333",
            fontWeight: "bold",
            cursor: "pointer",
            transition: "all 0.3s ease",
            fontSize: "0.95rem"
          }}
        >
          عدّ حشود لفيديو مسجل (Recorded Video)
        </button>
        <button
          type="button"
          onClick={() => {
            setStudioMode("live");
          }}
          className={`mode-btn`}
          style={{
            padding: "12px 24px",
            borderRadius: "8px",
            background: studioMode === "live" ? "linear-gradient(135deg, #00f0ff, #ff007f)" : "#111",
            color: "#fff",
            border: studioMode === "live" ? "none" : "1px solid #333",
            fontWeight: "bold",
            cursor: "pointer",
            transition: "all 0.3s ease",
            fontSize: "0.95rem"
          }}
        >
          بث كاميرا مباشر (Live Camera / RTSP)
        </button>
      </div>

      <div className="studio-grid-modern">
        <section className="studio-surface">
          {studioMode === "recorded" ? (
            <div className="studio-block">
              <div className="studio-block__head">
                <div>
                  <p className="section-kicker">Input Video</p>
                  <h2>ارفع الفيديو لحساب الحشود وتتبع الأشخاص</h2>
                </div>
                <span className="status-badge">
                  {loading ? "Processing" : "Ready"}
                </span>
              </div>

              <form onSubmit={onSubmit} className="studio-form">
                <label className="upload-field" htmlFor="crowd-video-upload">
                  <input
                    id="crowd-video-upload"
                    type="file"
                    accept="video/mp4,video/avi,video/quicktime,video/x-matroska,video/*"
                    onChange={onFileChange}
                  />
                  <div className="upload-orb" style={{ background: "linear-gradient(135deg, #00f0ff, #ff007f)" }}>C</div>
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
                  className="upload-button"
                  style={{ background: "linear-gradient(135deg, #00f0ff, #ff007f)", color: "#fff", fontWeight: "bold" }}
                  disabled={!selectedFile || loading}
                >
                  {loading ? "جاري تتبع الحشود والعد..." : "ابدأ تحليل الحشود"}
                </button>
              </form>

              {error ? <div className="studio-alert studio-alert-error">{error}</div> : null}
            </div>
          ) : (
            <div className="studio-block">
              <div className="studio-block__head">
                <div>
                  <p className="section-kicker">Live Stream Control</p>
                  <h2>تغذية كاميرا الويب أو كاميرا مراقبة IP</h2>
                </div>
                <span className="status-badge" style={{ backgroundColor: isLiveStreaming ? "#ff007f" : "#222" }}>
                  {isLiveStreaming ? "Streaming" : "Ready"}
                </span>
              </div>

              <div className="studio-form" style={{ marginTop: "15px" }}>
                <div style={{ marginBottom: "20px" }}>
                  <label style={{ display: "block", marginBottom: "8px", color: "#aaa", fontSize: "0.85rem" }}>
                    مصدر تغذية البث (رقم الكاميرا أو رابط RTSP)
                  </label>
                  <input
                    type="text"
                    value={liveSource}
                    onChange={(e) => setLiveSource(e.target.value)}
                    placeholder="أدخل 0 للويبكام أو ضع رابط RTSP"
                    style={{
                      width: "100%",
                      padding: "12px",
                      borderRadius: "8px",
                      background: "#111",
                      border: "1px solid #333",
                      color: "#fff",
                      fontSize: "0.95rem"
                    }}
                  />
                  <p style={{ fontSize: "0.75rem", color: "#666", marginTop: "6px", lineHeight: "1.4" }}>
                    ملاحظة: القيمة <strong>0</strong> تعني كاميرا الويب الافتراضية للجهاز. للبث من كاميرات المراقبة، أدخل رابط RTSP الخاص بالبث.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleLiveToggle}
                  className="upload-button"
                  style={{
                    background: isLiveStreaming ? "#ff0055" : "linear-gradient(135deg, #00f0ff, #ff007f)",
                    color: "#fff",
                    fontWeight: "bold",
                    border: "none",
                    padding: "12px",
                    borderRadius: "8px",
                    width: "100%",
                    cursor: "pointer",
                    fontSize: "0.95rem"
                  }}
                >
                  {isLiveStreaming ? "إيقاف البث المباشر" : "تشغيل البث وتتبع الكثافة"}
                </button>
              </div>
            </div>
          )}

          <div className="studio-block">
            <div className="studio-block__head">
              <div>
                <p className="section-kicker">Algorithm Flow</p>
                <h2>خطوات معالجة عد الحشود</h2>
              </div>
            </div>

            <div className="step-stack">
              {steps.map((step, index) => (
                <div
                  key={step.title}
                  className={`step-item ${loading || isLiveStreaming ? "is-active" : ""}`}
                >
                  <span className="step-pulse" style={{ backgroundColor: "#ff007f" }}>{index + 1}</span>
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
                      <p className="section-kicker">Original</p>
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
                      <p className="section-kicker">Tracked & Counted</p>
                      <h3>الفيديو المعالج وتتبع الحشود</h3>
                    </div>
                    <span className="video-meta">
                      {result ? "اكتمل التتبع" : "لم يتم التحليل بعد"}
                    </span>
                  </div>

                  {loading ? (
                    <div className="loading-stage">
                      <div className="loading-ring" style={{ borderTopColor: "#ff007f" }} />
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
                          className="result-link"
                          style={{ color: "#00f0ff" }}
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

              <div className="result-stats" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
                <article className="stat-card" style={{ borderRight: "3px solid #ff007f" }}>
                  <span>أعلى كثافة حشود</span>
                  <strong>{result?.max_count ?? 0} شخص</strong>
                </article>
                <article className="stat-card" style={{ borderRight: "3px solid #00f0ff" }}>
                  <span>متوسط الحشود</span>
                  <strong>{result?.avg_count ?? 0} شخص</strong>
                </article>
                <article className="stat-card" style={{ borderRight: "3px solid #4caf50" }}>
                  <span>إجمالي الأشخاص الفريدين</span>
                  <strong>{result?.unique_objects ?? 0} شخص</strong>
                </article>
              </div>

              {result?.crowd_records && result.crowd_records.length > 0 ? (
                <div className="studio-block">
                  <div className="timeline-head">
                    <div>
                      <p className="section-kicker">Density Curve</p>
                      <h2>منحنى التغير الزمني لكثافة الحشود</h2>
                    </div>
                  </div>
                  <DensityChart records={result.crowd_records} />
                </div>
              ) : null}
            </>
          ) : (
            <div className="video-stack-modern" style={{ gridTemplateColumns: "1fr" }}>
              <article className="video-stage" style={{ width: "100%" }}>
                <div className="video-stage__head">
                  <div>
                    <p className="section-kicker">Live Stream Feed</p>
                    <h3>بث الكاميرا المحلل مباشرة (RTSP/Webcam)</h3>
                  </div>
                  <span className="status-badge" style={{ backgroundColor: isLiveStreaming ? "#ff007f" : "#222", padding: "4px 8px" }}>
                    {isLiveStreaming ? "بث حي نشط" : "متوقف"}
                  </span>
                </div>

                {isLiveStreaming ? (
                  <div style={{ position: "relative", width: "100%", textAlign: "center", margin: "10px 0" }}>
                    <img
                      src={`${toAbsoluteMediaUrl("/ai/crowd-count/live")}?source=${liveSource}&t=${Date.now()}`}
                      className="video-frame-modern"
                      alt="Live Tracked Feed"
                      style={{ maxWidth: "100%", borderRadius: "12px", border: "2px solid #00f0ff" }}
                    />
                    <div style={{ marginTop: "15px", display: "flex", gap: "12px", justifyContent: "center" }}>
                      <span className="meta-chip" style={{ backgroundColor: "rgba(0,240,255,0.15)", color: "#00f0ff" }}>نموذج تتبع فوري</span>
                      <span className="meta-chip" style={{ backgroundColor: "rgba(255,0,127,0.15)", color: "#ff007f" }}>أوزان MOT17 YOLOX</span>
                    </div>
                  </div>
                ) : (
                  <div className="studio-empty" style={{ height: "350px" }}>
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
                <p className="section-kicker">Metrics & Info</p>
                <h2>معلومات وتوقيت معالجة الفيديو</h2>
              </div>
            </div>

            {result && studioMode === "recorded" ? (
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

