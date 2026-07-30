"use client";

import { useState, useEffect, type FormEvent, type ChangeEvent, type DragEvent } from "react";
import {
  searchVideoText,
  searchVideoImage,
  indexVideoUpload,
  getSearchStats,
  toAbsoluteMediaUrl,
  type SearchResultItem,
  type SearchStatsResponse,
} from "../api";
import { useModel } from "@/lib/ModelContext";
import { ModelSelector } from "@/components/ModelSelector";

type SearchMode = "text" | "image";

export function VideoSearchStudio() {
  // Step 1: Video File & Drag & Drop State
  const [videoFile, setVideoFile] = useState<File | null>(null);
  const [videoFileName, setVideoFileName] = useState<string | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);

  // Analysis & Progress State
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isAnalyzed, setIsAnalyzed] = useState(false);
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState<string>("");
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [analysisStatsMsg, setAnalysisStatsMsg] = useState<string | null>(null);

  // Search Controls State
  const [searchMode, setSearchMode] = useState<SearchMode>("text");
  const [query, setQuery] = useState("");
  const [queryImage, setQueryImage] = useState<File | null>(null);
  const [queryImagePreview, setQueryImagePreview] = useState<string | null>(null);
  const [backend, setBackend] = useState<"local" | "gemini" | "qwen-cloud">("local");
  const [confidence, setConfidence] = useState(0.35);
  const { model } = useModel();

  // Search Results State
  const [isSearching, setIsSearching] = useState(false);
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  // Collection Stats
  const [stats, setStats] = useState<SearchStatsResponse | null>(null);

  // Video Clip Player Modal State
  const [playingClipUrl, setPlayingClipUrl] = useState<string | null>(null);
  const [playingClipTitle, setPlayingClipTitle] = useState<string | null>(null);

  useEffect(() => {
    fetchStats();
  }, [backend]);

  async function fetchStats() {
    try {
      const data = await getSearchStats(backend);
      setStats(data);
      if (data.indexed_filenames && data.indexed_filenames.length > 0 && !videoFileName) {
        setVideoFileName(data.indexed_filenames[0]);
        setIsAnalyzed(true);
        setAnalysisStatsMsg(`توجد ${data.total_chunks} شريحة مفهرسة جاهزة للبحث.`);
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
    setVideoFile(file);
    setVideoFileName(file.name);
    setIsAnalyzed(false);
    setProgress(0);
    setStage("");
    setAnalysisStatsMsg(null);
    setAnalysisError(null);
    setHasSearched(false);
    setSearchResults([]);
  }

  // ── Realistic Progress Simulation during Upload ──
  async function handleAnalyzeVideo(e: FormEvent) {
    e.preventDefault();
    if (!videoFile) return;

    setIsAnalyzing(true);
    setAnalysisError(null);
    setAnalysisStatsMsg(null);
    setProgress(5);
    setStage("جارٍ تجهيز ملف الفيديو والتحقق من الصيغة...");

    // Smooth progress timer up to 98%
    const interval = setInterval(() => {
      setProgress((prev) => {
        if (prev < 30) {
          setStage("جارٍ تجهيز شُرائح الفيديو (OpenCV Keyframes)...");
          return prev + 5;
        } else if (prev < 75) {
          setStage("جارٍ استخلاص المتجهات الدلالية (PyTorch CUDA FP16)...");
          return prev + 3;
        } else if (prev < 98) {
          setStage("جارٍ حفظ الفهرس في قاعدة البيانات المتجهية (ChromaDB)...");
          return prev + 1;
        }
        return prev;
      });
    }, 200);

    try {
      const res = await indexVideoUpload(videoFile, 30, 5, backend, model);
      clearInterval(interval);
      setProgress(100);
      setStage("اكتملت الفهرسة بنجاح!");
      setIsAnalyzed(true);
      setAnalysisStatsMsg(
        `تمت فهرسة الفيديو بنجاح! تم حفظ ${res.indexed_chunks} شريحة ومتجهات دلالية. يمكنك الآن كتابة وصفك والبحث مباشرة.`
      );
      fetchStats();
    } catch (err: any) {
      clearInterval(interval);
      setProgress(0);
      setStage("");
      setAnalysisError(err?.message || "فشلت عملية تحليل وفهرسة الفيديو.");
    } finally {
      setIsAnalyzing(false);
    }
  }

  function handleImageSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      setQueryImage(file);
      setQueryImagePreview(URL.createObjectURL(file));
    }
  }

  async function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    if (searchMode === "text" && !query.trim()) return;
    if (searchMode === "image" && !queryImage) return;

    setIsSearching(true);
    setSearchError(null);
    setHasSearched(false);

    try {
      let res;
      if (searchMode === "text") {
        res = await searchVideoText(query, 5, confidence, backend, model);
      } else {
        res = await searchVideoImage(queryImage!, 5, confidence, backend, model);
      }
      setSearchResults(res.results || []);
      setHasSearched(true);
    } catch (err: any) {
      setSearchError(err?.message || "حدث خطأ أثناء إجراء البحث الدلالي.");
    } finally {
      setIsSearching(false);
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
                className="search-input"
                style={{ width: "auto", padding: "6px 12px", fontSize: "0.85rem" }}
              >
                <option value="local">PyTorch Qwen Local (CUDA 13.0 - محلي)</option>
                <option value="gemini">Google Gemini API (سحابي)</option>
                <option value="qwen-cloud">Alibaba DashScope (Qwen Cloud)</option>
              </select>
            </div>
            <ModelSelector />

            {/* Search Mode Toggle */}
            <div style={{ display: "flex", gap: "8px", marginBottom: "14px" }}>
              <button
                type="button"
                onClick={() => setSearchMode("text")}
                style={{
                  flex: 1,
                  padding: "8px",
                  borderRadius: "8px",
                  fontSize: "0.85rem",
                  border: "1px solid rgba(255,255,255,0.15)",
                  background: searchMode === "text" ? "rgba(99, 102, 241, 0.25)" : "transparent",
                  color: "#fff",
                  fontWeight: searchMode === "text" ? "bold" : "normal",
                  cursor: "pointer",
                }}
              >
                📝 وصف نصي طبيعي
              </button>
              <button
                type="button"
                onClick={() => setSearchMode("image")}
                style={{
                  flex: 1,
                  padding: "8px",
                  borderRadius: "8px",
                  fontSize: "0.85rem",
                  border: "1px solid rgba(255,255,255,0.15)",
                  background: searchMode === "image" ? "rgba(99, 102, 241, 0.25)" : "transparent",
                  color: "#fff",
                  fontWeight: searchMode === "image" ? "bold" : "normal",
                  cursor: "pointer",
                }}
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
