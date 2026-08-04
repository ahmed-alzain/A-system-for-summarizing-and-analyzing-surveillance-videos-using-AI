"use client";

import { useCallback, useMemo, useRef, useState, type ChangeEvent, type DragEvent, type FormEvent } from "react";

import { submitSummarizeAsync, pollTaskStatus, toAbsoluteMediaUrl } from "../api";
import type { SummarizeVideoResult } from "../api";
import { useToast } from "@/components/Toast";

const steps = [
  {
    title: "استقبال الملف",
    description: "رفع الفيديو إلى الخادم مع الحفاظ على معاينة مباشرة داخل الواجهة.",
  },
  {
    title: "تحليل المشاهد",
    description: "اكتشاف فترات الحركة واختيار المقاطع الأكثر أهمية في التسجيل.",
  },
  {
    title: "توليد الملخص",
    description: "تركيب الفيديو المختصر وتجهيزه بصيغة قابلة للعرض والفتح مباشرة.",
  },
];

export function SummarizationStudio() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sourcePreviewUrl, setSourcePreviewUrl] = useState<string | null>(null);
  const [summaryPlaybackError, setSummaryPlaybackError] = useState<string | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SummarizeVideoResult | null>(null);

  // Progress state
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState("");

  // GPU toggle
  const [useGpu, setUseGpu] = useState(false);

  const [isDragOver, setIsDragOver] = useState(false);
  const { showToast } = useToast();
  const abortRef = useRef<AbortController | null>(null);

  const summaryVideoUrl = useMemo(
    () => toAbsoluteMediaUrl(result?.summary_video_url),
    [result?.summary_video_url],
  );

  const sourceVideoUrl = useMemo(() => {
    if (sourcePreviewUrl) return sourcePreviewUrl;
    return toAbsoluteMediaUrl(result?.source_video_url);
  }, [result?.source_video_url, sourcePreviewUrl]);

  const onProgress = useCallback((pct: number, stg: string) => {
    setProgress(pct);
    setStage(stg);
  }, []);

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
      setSummaryPlaybackError(null);
      setResult(null);
      setProgress(0);
      setStage("");
      setSourcePreviewUrl(URL.createObjectURL(file));
    }
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setSummaryPlaybackError(null);
    setResult(null);
    setProgress(0);
    setStage("");

    if (file) {
      setSourcePreviewUrl(URL.createObjectURL(file));
    } else {
      setSourcePreviewUrl(null);
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile) return;

    setLoading(true);
    setError(null);
    setResult(null);
    setProgress(0);
    setStage("رفع الملف...");
    setSummaryPlaybackError(null);

    abortRef.current = new AbortController();

    try {
      // 1. Submit async job
      const taskId = await submitSummarizeAsync(selectedFile, useGpu);
      setStage("تم الرفع، في انتظار المعالجة...");

      // 2. Poll for progress
      const finalResult = await pollTaskStatus(
        taskId,
        onProgress,
        abortRef.current.signal,
      ) as SummarizeVideoResult;

      setResult(finalResult);
      setProgress(100);
      setStage("اكتمل!");
      showToast("تم تلخيص الفيديو بنجاح! 🎉", "success");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "حدث خطأ غير متوقع";
      setError(msg);
      showToast(msg, "error");
    } finally {
      setLoading(false);
      abortRef.current = null;
    }
  }

  return (
    <div className="studio-grid-modern">
      <section className="studio-surface">
        <div className="studio-block">
          <div className="studio-block__head">
            <div>
              <p className="section-kicker">رفع الملف</p>
              <h2>أدخل الفيديو الذي تريد تلخيصه</h2>
            </div>
            <span className="status-badge">
              {loading ? `%${progress}` : "جاهز"}
            </span>
          </div>

          <form onSubmit={onSubmit} className="studio-form">
            <label
              className={`upload-field ${isDragOver ? "upload-field--drag-over" : ""} ${selectedFile ? "upload-field--selected" : ""}`}
              htmlFor="video-upload"
              onDragOver={onDragOver}
              onDragLeave={onDragLeave}
              onDrop={onDrop}
            >
              <input
                id="video-upload"
                type="file"
                accept="video/mp4,video/avi,video/quicktime,video/x-matroska,video/*"
                onChange={onFileChange}
              />
              <div className="upload-orb">AI</div>
              <strong>اسحب الفيديو هنا أو اضغط لاختياره</strong>
              <p className="upload-note">
                صممت هذه الواجهة لتكون واضحة أثناء العرض: اختيار الملف، بدء
                التلخيص، ثم استلام النتيجة في نفس الشاشة.
              </p>
            </label>

            {/* ── GPU / CPU toggle ── */}
            <div className="toggle-row">
              <span className="toggle-label">طريقة المعالجة</span>
              <div className="toggle-group">
                <button
                  type="button"
                  className={`toggle-btn ${!useGpu ? "toggle-btn--active" : ""}`}
                  onClick={() => setUseGpu(false)}
                  disabled={loading}
                >
                  <span>🖥️</span> CPU
                </button>
                <button
                  type="button"
                  className={`toggle-btn ${useGpu ? "toggle-btn--active" : ""}`}
                  onClick={() => setUseGpu(true)}
                  disabled={loading}
                >
                  <span>⚡</span> GPU (CUDA)
                </button>
              </div>
            </div>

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
              disabled={!selectedFile || loading}
            >
              {loading ? `%${progress} — ${stage}` : "ابدأ التلخيص"}
            </button>
          </form>

          {/* ── Progress bar ── */}
          {loading || progress > 0 ? (
            <div className="progress-shell">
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

          {error ? <div className="studio-alert studio-alert-error">{error}</div> : null}
        </div>

        <div className="studio-block">
          <div className="studio-block__head">
            <div>
              <p className="section-kicker">خطوات المعالجة</p>
              <h2>ما الذي يفعله النظام حاليًا؟</h2>
            </div>
          </div>

          <div className="step-stack">
            {steps.map((step, index) => (
              <div
                key={step.title}
                className={`step-item ${loading ? "is-active" : ""}`}
              >
                <span className="step-pulse">{index + 1}</span>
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
        <div className="video-stack-modern">
          <article className="video-stage">
            <div className="video-stage__head">
              <div>
                <p className="section-kicker">المصدر</p>
                <h3>الفيديو الأصلي</h3>
              </div>
              <span className="video-meta">
                {selectedFile ? "جاهز للمعاينة" : "بانتظار اختيار ملف"}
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
                  هذا هو الملف الذي اخترته.
                </p>
              </>
            ) : (
              <div className="studio-empty">
                <div>
                  <strong>لا توجد معاينة بعد</strong>
                  <p>بمجرد اختيار ملف فيديو ستظهر معاينته هنا.</p>
                </div>
              </div>
            )}
          </article>

          <article className="video-stage">
            <div className="video-stage__head">
              <div>
                <p className="section-kicker">الملخص</p>
                <h3>الفيديو الملخّص</h3>
              </div>
              <span className="video-meta">
                {result ? "تم إنشاء النتيجة" : "لم يبدأ التلخيص بعد"}
              </span>
            </div>

            {loading ? (
              <div className="loading-stage">
                <div className="loading-ring" />
                <strong>يتم الآن تحليل المشاهد... {progress}%</strong>
                <p>{stage}</p>
              </div>
            ) : summaryVideoUrl ? (
              <>
                <video
                  key={summaryVideoUrl}
                  controls
                  preload="metadata"
                  className="video-frame-modern"
                  onError={() =>
                    setSummaryPlaybackError(
                      "تعذر تشغيل الفيديو داخل المشغل. استخدم رابط الفتح المباشر بالأسفل.",
                    )
                  }
                >
                  <source src={summaryVideoUrl} type="video/mp4" />
                </video>
                <p className="video-caption">
                  هذه النسخة الناتجة من عملية التلخيص.
                </p>
                <div className="video-link-row">
                  <a
                    href={summaryVideoUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="result-link"
                  >
                    فتح الفيديو الملخّص مباشرة
                  </a>
                </div>
                {summaryPlaybackError ? (
                  <div className="studio-alert studio-alert-error">
                    {summaryPlaybackError}
                  </div>
                ) : null}
              </>
            ) : (
              <div className="studio-empty">
                <div>
                  <strong>النتيجة ستظهر هنا</strong>
                  <p>بعد انتهاء المعالجة، سيعرض النظام الفيديو الملخّص هنا.</p>
                </div>
              </div>
            )}
          </article>
        </div>

        <div className="result-stats">
          <article className="stat-card">
            <span>المشاهد المهمة</span>
            <strong>{result?.segment_count ?? 0}</strong>
          </article>
          <article className="stat-card">
            <span>إطارات الحركة</span>
            <strong>{result?.motion_frame_count ?? 0}</strong>
          </article>
          <article className="stat-card">
            <span>اسم الجلسة</span>
            <strong>{result?.video_name ?? "--"}</strong>
          </article>
        </div>

        <div className="studio-block">
          <div className="timeline-head">
            <div>
              <p className="section-kicker">الخط الزمني</p>
              <h2>المقاطع المستخرجة من الفيديو</h2>
            </div>
            {result?.timeline?.length ? (
              <span className="result-inline">
                {result.timeline.length} مقطع
              </span>
            ) : null}
          </div>

          {result?.timeline?.length ? (
            <div className="timeline-stack">
              {result.timeline.map((segment, index) => (
                <div
                  key={`${segment.start_time}-${segment.end_time}`}
                  className="timeline-row"
                >
                  <span>{index + 1}</span>
                  <div>
                    <strong>
                      {segment.start_time.toFixed(2)}s -{" "}
                      {segment.end_time.toFixed(2)}s
                    </strong>
                    <p>المدة: {segment.duration.toFixed(2)} ثانية</p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="studio-empty">
              <div>
                <strong>لا توجد نتائج زمنية بعد</strong>
                <p>بمجرد إنهاء التلخيص، سيعرض النظام المقاطع هنا.</p>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
