"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent, type DragEvent } from "react";
import {
  searchVideoText,
  searchVideoImage,
  submitSearchIndexAsync,
  getSearchStats,
  pollTaskStatus,
  toAbsoluteMediaUrl,
  type SearchResultItem,
  type SearchIndexResponse,
  type SearchStatsResponse,
} from "../api";
import { useModel } from "@/lib/ModelContext";
import { ModelSelector } from "@/components/ModelSelector";
import { useAIStudio } from "@/lib/AIStudioContext";

type SearchMode = "text" | "image";

export function VideoSearchStudio() {
  const { videoSearch, updateVideoSearch } = useAIStudio();
  const {
    videoFile,
    videoFileName,
    isAnalyzing,
    isAnalyzed,
    progress,
    stage,
    analysisError,
    analysisStatsMsg,
    searchMode,
    query,
    queryImage,
    queryImagePreview,
    backend,
    confidence,
    isSearching,
    searchResults,
    searchError,
    hasSearched,
    stats,
  } = videoSearch;

  const [isDragOver, setIsDragOver] = useState(false);
  const { model } = useModel();

  // Video Clip Player Modal State (transient for player modal)
  const [playingClipUrl, setPlayingClipUrl] = useState<string | null>(null);
  const [playingClipTitle, setPlayingClipTitle] = useState<string | null>(null);

  const setSearchMode = (mode: SearchMode) => updateVideoSearch({ searchMode: mode });
  const setQuery = (q: string) => updateVideoSearch({ query: q });
  const setBackend = (b: "local" | "gemini" | "qwen-cloud") => updateVideoSearch({ backend: b });
  const setConfidence = (c: number) => updateVideoSearch({ confidence: c });

  useEffect(() => {
    fetchStats();
  }, [backend]);

  async function fetchStats() {
    try {
      const data = await getSearchStats(backend);
      updateVideoSearch({ stats: data });
      if (data.indexed_filenames && data.indexed_filenames.length > 0 && !videoFileName) {
        updateVideoSearch({
          stats: data,
          videoFileName: data.indexed_filenames[data.indexed_filenames.length - 1],
          isAnalyzed: true,
          analysisStatsMsg: `توجد ${data.total_chunks} شريحة مفهرسة جاهزة للبحث.`,
        });
      }
    } catch {
      // Ignore initial stats load error
    }
  }

  // ── Drag & Drop Handlers ──
  function handleDragOver(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  }

  function handleDragLeave(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  }

  function handleDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);

    const file = e.dataTransfer.files?.[0];
    if (file && (file.type.startsWith("video/") || file.name.match(/\.(mp4|mov|avi|mkv)$/i))) {
      selectVideo(file);
    }
  }

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) selectVideo(file);
  }

  function selectVideo(file: File) {
    updateVideoSearch({
      videoFile: file,
      videoFileName: file.name,
      isAnalyzed: false,
      progress: 0,
      stage: "",
      analysisStatsMsg: null,
      analysisError: null,
      hasSearched: false,
      searchResults: [],
    });
  }

  // ── Realistic Progress Simulation during Upload ──
  async function handleAnalyzeVideo(e: FormEvent) {
    e.preventDefault();
    if (!videoFile) return;

    updateVideoSearch({
      isAnalyzing: true,
      analysisError: null,
      analysisStatsMsg: null,
      progress: 0,
      stage: "جارٍ رفع الفيديو وبدء الفهرسة...",
    });

    try {
      const taskId = await submitSearchIndexAsync(videoFile, 30, 10, backend, model);
      const res = await pollTaskStatus(
        taskId,
        (pct, stg) => {
          updateVideoSearch({ progress: pct, stage: stg });
        },
      ) as SearchIndexResponse;
      updateVideoSearch({
        progress: 100,
        stage: "اكتملت الفهرسة بنجاح!",
        videoFileName: res.video_name,
        isAnalyzed: true,
        analysisStatsMsg: `تمت فهرسة الفيديو بنجاح! تم حفظ ${res.indexed_chunks} شريحة ومتجهات دلالية. يمكنك الآن كتابة وصفك والبحث مباشرة.`,
        isAnalyzing: false,
      });
      fetchStats();
    } catch (err: any) {
      updateVideoSearch({
        progress: 0,
        stage: "",
        analysisError: err?.message || "فشلت عملية تحليل وفهرسة الفيديو.",
        isAnalyzing: false,
      });
    }
  }

  function handleImageSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      updateVideoSearch({
        queryImage: file,
        queryImagePreview: URL.createObjectURL(file),
      });
    }
  }

  async function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    if (searchMode === "text" && !query.trim()) return;
    if (searchMode === "image" && !queryImage) return;

    updateVideoSearch({
      isSearching: true,
      searchError: null,
      hasSearched: false,
    });

    try {
      let res;
      if (searchMode === "text") {
        res = await searchVideoText(query, 10, confidence, backend, model, videoFileName || undefined, true);
      } else {
        res = await searchVideoImage(queryImage!, 10, confidence, backend, model, videoFileName || undefined);
      }
      updateVideoSearch({
        searchResults: res.results || [],
        hasSearched: true,
        isSearching: false,
      });
    } catch (err: any) {
      updateVideoSearch({
        searchError: err?.message || "حدث خطأ أثناء إجراء البحث الدلالي.",
        isSearching: false,
      });
    }
  }

  function openVideoPlayer(clipUrl?: string | null, title?: string) {
    if (!clipUrl) return;
    const absUrl = toAbsoluteMediaUrl(clipUrl);
    if (absUrl) {
      setPlayingClipUrl(absUrl);
      setPlayingClipTitle(title || "معاينة المقطع المطابق");
    }
  }

  return (
    <div className="studio-grid-modern">
      {/* Sidebar Section: Step 1 (Dropzone & Indexing) + Step 2 (Search Inputs) */}
      <section className="studio-surface">
        <div className="studio-block">

          {/* Header */}
          <div className="studio-block__head">
            <div>
              <p className="section-kicker">استوديو البحث بالفيديو</p>
              <h2>أرسل الفيديو ثم ابحث في محتواه</h2>
            </div>
            <span className="status-badge">
              {isAnalyzing
                ? `%${progress} — جارٍ التحليل`
                : isAnalyzed
                ? "جاهز للبحث ✨"
                : "في انتظار اختيار فيديو"}
            </span>
          </div>

          {/* STEP 1: DROPZONE & ANALYSIS */}
          <form onSubmit={handleAnalyzeVideo} className="studio-form" style={{ marginTop: "16px" }}>
            <label
              className={`upload-field ${isDragOver ? "upload-field--drag-over" : ""} ${videoFile ? "upload-field--selected" : ""}`}
              htmlFor="video-search-upload"
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
            >
              <input
                id="video-search-upload"
                type="file"
                accept="video/mp4,video/mov,video/avi,video/x-matroska,video/*"
                onChange={handleFileChange}
              />
              <div className="upload-orb">🔍</div>
              <strong>{isDragOver ? "اترك الملف هنا للرفع والتفحص" : "اسحب الفيديو هنا أو اضغط لاختياره"}</strong>
              <p className="upload-note">
                يدعم كافة صيغ كاميرات المراقبة والتسجيلات (.mp4, .mov). يتم استخراج المتجهات محلياً عبر GPU CUDA 13.0.
              </p>
            </label>

            {videoFile && (
              <div className="upload-file-card">
                <span className="helper-copy">الملف المختار</span>
                <strong>{videoFile.name}</strong>
                <span className="helper-copy">
                  الحجم التقريبي: {(videoFile.size / (1024 * 1024)).toFixed(2)} MB
                </span>
              </div>
            )}

            {videoFile && !isAnalyzed && (
              <button
                type="submit"
                className="upload-button"
                style={{ marginTop: "12px" }}
                disabled={isAnalyzing}
              >
                {isAnalyzing ? `%${progress} — ${stage}` : "🚀 ابدأ تحليل وفهرسة الفيديو للبحث"}
              </button>
            )}
          </form>

          {/* ── Real Progress Bar Display ── */}
          {(isAnalyzing || progress > 0) && (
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
          )}

          {analysisStatsMsg && (
            <div style={{ marginTop: "12px", padding: "12px", background: "rgba(76, 175, 80, 0.15)", border: "1px solid rgba(76, 175, 80, 0.3)", borderRadius: "8px", color: "#81c784", fontSize: "0.88rem" }}>
              ✅ {analysisStatsMsg}
            </div>
          )}
          {analysisError && (
            <div style={{ marginTop: "12px", padding: "12px", background: "rgba(244, 67, 54, 0.15)", border: "1px solid rgba(244, 67, 54, 0.3)", borderRadius: "8px", color: "#ff8a80", fontSize: "0.88rem" }}>
              ⚠️ {analysisError}
            </div>
          )}

          {/* STEP 2: SEARCH INPUTS (UNLOCKED AFTER ANALYSIS OR EXISTING INDEX) */}
          <div style={{ marginTop: "28px", opacity: isAnalyzed ? 1 : 0.45, pointerEvents: isAnalyzed ? "auto" : "none", transition: "all 0.3s ease" }}>
            <div style={{ borderTop: "1px solid rgba(255,255,255,0.08)", paddingTop: "20px", marginBottom: "16px" }}>
              <p className="section-kicker">خطوة (2)</p>
              <h3 style={{ margin: "0 0 12px", fontSize: "1.1rem" }}>ابحث في محتوى الفيديو</h3>
            </div>

            {/* Backend Selector */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "14px" }}>
              <span className="helper-copy">محرك الـ Embeddings:</span>
              <select
                value={backend}
                onChange={(e) => setBackend(e.target.value as any)}
                className="custom-select"
              >
                <option value="local">Local VLM Engine (CUDA 13.0 - محلي)</option>
              </select>
            </div>

            {/* Search Mode Toggle */}
            <div style={{ display: "flex", gap: "8px", marginBottom: "14px" }}>
              <button
                type="button"
                onClick={() => setSearchMode("text")}
                className={`search-tab-btn ${searchMode === "text" ? "search-tab-btn--active" : ""}`}
              >
                📝 وصف نصي طبيعي
              </button>
              <button
                type="button"
                onClick={() => setSearchMode("image")}
                className={`search-tab-btn ${searchMode === "image" ? "search-tab-btn--active" : ""}`}
              >
                🖼️ صورة مرجعية
              </button>
            </div>

            <form onSubmit={handleSearchSubmit} className="studio-form">
              {searchMode === "text" ? (
                <div className="search-input-wrapper">
                  <input
                    type="text"
                    className="search-input"
                    placeholder="ما الذي تبحث عنه؟ مثلاً: سيارة حمراء تتوقف، شخص يحمل حقيبة..."
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    disabled={!isAnalyzed}
                  />
                  <button
                    type="submit"
                    className="search-submit-btn"
                    disabled={isSearching || !query.trim() || !isAnalyzed}
                  >
                    {isSearching ? <span className="search-spinner" /> : "بحث"}
                  </button>
                </div>
              ) : (
                <div>
                  <div style={{ border: "1px dashed rgba(255,255,255,0.2)", padding: "14px", borderRadius: "10px", textAlign: "center" }}>
                    <input
                      type="file"
                      accept="image/*"
                      onChange={handleImageSelect}
                      id="search-img-input"
                      style={{ display: "none" }}
                    />
                    <label htmlFor="search-img-input" style={{ cursor: "pointer", display: "block" }}>
                      {queryImagePreview ? (
                        <img
                          src={queryImagePreview}
                          alt="Query preview"
                          style={{ maxHeight: "110px", borderRadius: "6px", margin: "0 auto 6px" }}
                        />
                      ) : (
                        <div style={{ fontSize: "24px" }}>📸</div>
                      )}
                      <span style={{ fontSize: "0.85rem" }}>{queryImage ? queryImage.name : "اختر صورة للبحث عن مشاهد مشابهة"}</span>
                    </label>
                  </div>
                  <button
                    type="submit"
                    className="upload-button"
                    style={{ marginTop: "8px" }}
                    disabled={isSearching || !queryImage || !isAnalyzed}
                  >
                    {isSearching ? "جارٍ البحث بالصورة..." : "ابحث بالصورة في الفيديو"}
                  </button>
                </div>
              )}

              {/* Confidence Threshold Slider */}
              <div style={{ marginTop: "14px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", color: "var(--text-soft)" }}>
                  <span>نسبة المطابقة الأدنى:</span>
                  <strong style={{ color: "#fff" }}>{Math.round(confidence * 100)}%</strong>
                </div>
                <input
                  type="range"
                  min="0.15"
                  max="0.80"
                  step="0.05"
                  value={confidence}
                  onChange={(e) => setConfidence(parseFloat(e.target.value))}
                  style={{ width: "100%", marginTop: "6px" }}
                />
              </div>
            </form>

            {searchError && (
              <div style={{ marginTop: "12px", padding: "10px", background: "rgba(244, 67, 54, 0.15)", borderRadius: "8px", color: "#ff8a80", fontSize: "0.85rem" }}>
                ⚠️ {searchError}
              </div>
            )}
          </div>

        </div>
      </section>

      {/* Main Results Display & Video Player */}
      <section className="studio-results">
        <div className="studio-block">
          <div className="timeline-head">
            <div>
              <p className="section-kicker">النتائج والتحليل</p>
              <h2>المقاطع المطابقة في الفيديو</h2>
            </div>
            {hasSearched && (
              <span className="result-inline">{searchResults.length} نتائج مطابقة</span>
            )}
          </div>

          {isSearching ? (
            <div className="loading-stage">
              <div className="loading-ring loading-ring--search" />
              <strong>جارٍ مقارنة المتجهات والبحث عن اللحظات المطابقة...</strong>
              <p>يتم تحليل الاستعلام دلالياً مع المقاطع المستخرجة بواسطة PyTorch و CUDA 13.0.</p>
            </div>
          ) : hasSearched ? (
            searchResults.length > 0 ? (
              <div className="search-results-stack">
                {searchResults.map((item) => (
                  <div key={item.id} className="search-result-card">
                    <div className="search-result-head">
                      <h3>{item.video_name}</h3>
                      <span
                        className="confidence-badge"
                        style={{
                          color:
                            item.score_percentage >= 80
                              ? "#4caf50"
                              : item.score_percentage >= 50
                              ? "#ff9800"
                              : "#f44336",
                        }}
                      >
                        {item.score_percentage}% مطابقة
                      </span>
                    </div>

                    <p className="search-result-desc">{item.description}</p>

                    <div className="search-result-meta">
                      <span className="result-time">
                        ⏱️ التوقيت: {item.time_range_str}
                      </span>
                      {item.clip_url && (
                        <button
                          type="button"
                          className="search-play-btn"
                          onClick={() => openVideoPlayer(item.clip_url, `${item.video_name} (${item.time_range_str})`)}
                        >
                          ▶ تشغيل المقطع المطابق
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="studio-empty" style={{ minHeight: "260px" }}>
                <div>
                  <strong>لم يتم العثور على نتائج بمستوى المطابقة المطلوب</strong>
                  <p>جرب تقليل عتبة نسبة المطابقة الأدنى أو تغيير صياغة الوصف.</p>
                </div>
              </div>
            )
          ) : (
            <div className="studio-empty" style={{ minHeight: "300px" }}>
              <div>
                <div className="search-empty-icon" style={{ fontSize: "40px", marginBottom: "10px" }}>🔍</div>
                <strong>اختر أو اسحب فيديو للبدء</strong>
                <p>قم بسحب وإسقاط ملف الفيديو ثم انقر على "تحليل وفهرسة الفيديو"، وسيمكنك فوراً كتابة أي وصف نصي أو إرسال صورة للبحث عن اللحظة المطلوبة.</p>
              </div>
            </div>
          )}
        </div>

        {/* Embedded Video Player Modal */}
        {playingClipUrl && (
          <div className="studio-block" style={{ border: "1px solid rgba(99,102,241,0.5)", background: "rgba(15,23,42,0.95)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
              <h3 style={{ margin: 0, fontSize: "1rem" }}>🎥 {playingClipTitle}</h3>
              <button
                type="button"
                onClick={() => setPlayingClipUrl(null)}
                style={{ background: "transparent", border: "none", color: "#fff", cursor: "pointer", fontSize: "1.2rem" }}
              >
                ✖
              </button>
            </div>
            <video
              src={playingClipUrl}
              controls
              autoPlay
              style={{ width: "100%", maxHeight: "380px", borderRadius: "8px", backgroundColor: "#000" }}
            />
          </div>
        )}
      </section>
    </div>
  );
}
