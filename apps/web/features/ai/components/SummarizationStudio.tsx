"use client";

import { Cpu, Zap } from "lucide-react";
import { useMemo, useState, type ChangeEvent, type DragEvent, type FormEvent } from "react";

import { toAbsoluteMediaUrl } from "../api";
import { useAIStudio } from "@/lib/AIStudioContext";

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
  const { summarization, updateSummarization, runSummarization } = useAIStudio();
  const {
    selectedFile,
    sourcePreviewUrl,
    summaryPlaybackError,
    loading,
    error,
    result,
    progress,
    stage,
    useGpu,
  } = summarization;

  const [isDragOver, setIsDragOver] = useState(false);

  const summaryVideoUrl = useMemo(
    () => toAbsoluteMediaUrl(result?.summary_video_url),
    [result?.summary_video_url],
  );

  const sourceVideoUrl = useMemo(() => {
    if (sourcePreviewUrl) return sourcePreviewUrl;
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
      updateSummarization({
        selectedFile: file,
        summaryPlaybackError: null,
        result: null,
        progress: 0,
        stage: "",
        sourcePreviewUrl: URL.createObjectURL(file),
      });
    }
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    updateSummarization({
      selectedFile: file,
      summaryPlaybackError: null,
      result: null,
      progress: 0,
      stage: "",
      sourcePreviewUrl: file ? URL.createObjectURL(file) : null,
    });
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile) return;
    runSummarization(selectedFile, useGpu);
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
                  onClick={() => updateSummarization({ useGpu: false })}
                  disabled={loading}
                >
                  <Cpu size={16} style={{ display: "inline-block", verticalAlign: "middle", marginLeft: "4px" }} /> CPU
                </button>
                <button
                  type="button"
                  className={`toggle-btn ${useGpu ? "toggle-btn--active" : ""}`}
                  onClick={() => updateSummarization({ useGpu: true })}
                  disabled={loading}
                >
                  <Zap size={16} style={{ display: "inline-block", verticalAlign: "middle", marginLeft: "4px" }} /> GPU (CUDA)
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
                    updateSummarization({
                      summaryPlaybackError:
                        "تعذر تشغيل الفيديو داخل المشغل. استخدم رابط الفتح المباشر بالأسفل.",
                    })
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
          <article className="stat-card stat-card--session" style={{ minWidth: 0 }}>
            <span>اسم الجلسة</span>
            <strong
              style={{
                wordBreak: "break-all",
                overflowWrap: "anywhere",
                whiteSpace: "normal",
                fontSize: "0.88rem",
                lineHeight: "1.4",
                marginTop: "6px",
                direction: "ltr",
              }}
            >
              {result?.video_name ?? "--"}
            </strong>
          </article>
        </div>
      </section>
    </div>
  );
}
