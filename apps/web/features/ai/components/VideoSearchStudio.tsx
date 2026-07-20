"use client";

import { useState, type FormEvent } from "react";

type SearchCategory =
  | "حركة"
  | "أشخاص"
  | "سيارات"
  | "وجوه"
  | "أحداث"
  | "كلام";

const categories: SearchCategory[] = [
  "حركة",
  "أشخاص",
  "سيارات",
  "وجوه",
  "أحداث",
  "كلام",
];

const demoResults = [
  {
    id: 1,
    label: "حركة مشبوهة",
    description: "مقطع يظهر نشاطًا غير معتاد في الزاوية الشمالية الشرقية خلال ساعات الفجر.",
    timeRange: "00:12:30 - 00:14:15",
    confidence: 94,
    tags: ["حركة", "ليل"],
  },
  {
    id: 2,
    label: "مركبة قادمة",
    description: "سيارة تدخل موقف السيارات وتتوقف بالقرب من المدخل الخلفي.",
    timeRange: "00:24:00 - 00:25:30",
    confidence: 87,
    tags: ["سيارات", "موقف"],
  },
  {
    id: 3,
    label: "تجمع أشخاص",
    description: "عدد كبير من الأشخاص يتجمعون عند البوابة الرئيسية — توصية بمراجعة الكثافة.",
    timeRange: "00:37:10 - 00:40:00",
    confidence: 91,
    tags: ["أشخاص", "كثافة"],
  },
];

export function VideoSearchStudio() {
  const [query, setQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<SearchCategory | null>(null);
  const [searched, setSearched] = useState(false);
  const [isSearching, setIsSearching] = useState(false);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim() && !selectedCategory) return;

    setIsSearching(true);
    setSearched(false);

    // Simulate search delay
    await new Promise((r) => setTimeout(r, 1200));

    setIsSearching(false);
    setSearched(true);
  }

  function handleCategoryClick(category: SearchCategory) {
    setSelectedCategory((prev) => (prev === category ? null : category));
  }

  return (
    <div className="studio-grid-modern">
      <section className="studio-surface">
        <div className="studio-block">
          <div className="studio-block__head">
            <div>
              <p className="section-kicker">بحث ذكي</p>
              <h2>ابحث داخل مقاطع الفيديو باستخدام النص</h2>
            </div>
            <span className="status-badge">
              {isSearching ? "جارٍ البحث..." : searched ? "تم البحث" : "جاهز"}
            </span>
          </div>

          <form onSubmit={handleSearch} className="studio-form">
            <div className="search-input-wrapper">
              <svg
                className="search-icon"
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.35-4.35" />
              </svg>
              <input
                type="text"
                className="search-input"
                placeholder="ماذا تبحث عنه في الفيديو؟ مثلاً: شخص يدخل, سيارة, حركة مفاجئة..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button
                type="submit"
                className="search-submit-btn"
                disabled={!query.trim() && !selectedCategory}
              >
                {isSearching ? (
                  <span className="search-spinner" />
                ) : (
                  "بحث"
                )}
              </button>
            </div>
          </form>

          <div className="search-categories">
            <p className="helper-copy">تصفية حسب النوع:</p>
            <div className="category-chips">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  className={`category-chip ${selectedCategory === cat ? "category-chip--active" : ""}`}
                  onClick={() => handleCategoryClick(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          <div className="search-hint">
            <div className="search-hint-icon">!</div>
            <div>
              <strong>ميزة قيد التطوير</strong>
              <p>
                البحث الذكي سيستخدم نموذج ذكاء اصطناعي متعدد الوسائط (Vision-Language Model)
                لتحليل محتوى الفيديو وفهم الأحداث والحركات بناءً على وصفك النصي.
                النتائج أدناه هي عرض توضيحي للمفهوم.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="studio-results">
        <div className="studio-block">
          <div className="timeline-head">
            <div>
              <p className="section-kicker">النتائج</p>
              <h2>مقاطع الفيديو المطابقة</h2>
            </div>
            {searched && (
              <span className="result-inline">{demoResults.length} نتيجة</span>
            )}
          </div>

          {isSearching ? (
            <div className="loading-stage">
              <div className="loading-ring loading-ring--search" />
              <strong>جارٍ تحليل الفيديو والبحث...</strong>
              <p>
                يتم الآن تطابق الوصف مع المقاطع المستخرجة من قاعدة بيانات الفيديو.
              </p>
            </div>
          ) : searched ? (
            <div className="search-results-stack">
              {demoResults.map((r) => (
                <div key={r.id} className="search-result-card">
                  <div className="search-result-head">
                    <h3>{r.label}</h3>
                    <span
                      className="confidence-badge"
                      style={{
                        color:
                          r.confidence >= 90
                            ? "#4caf50"
                            : r.confidence >= 80
                              ? "#ff9800"
                              : "#f44336",
                      }}
                    >
                      {r.confidence}% مطابقة
                    </span>
                  </div>
                  <p className="search-result-desc">{r.description}</p>
                  <div className="search-result-meta">
                    <span className="result-time">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="12" cy="12" r="10" />
                        <polyline points="12 6 12 12 16 14" />
                      </svg>
                      {r.timeRange}
                    </span>
                    <div className="result-tags">
                      {r.tags.map((tag) => (
                        <span key={tag} className="meta-chip meta-chip--small">
                          {tag}
                        </span>
                      ))}
                    </div>
                    <button type="button" className="search-play-btn">
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
                        <polygon points="5 3 19 12 5 21 5 3" />
                      </svg>
                      تشغيل المقطع
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="studio-empty" style={{ minHeight: "320px" }}>
              <div>
                <div className="search-empty-icon">
                  <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ opacity: 0.3 }}>
                    <circle cx="11" cy="11" r="8" />
                    <path d="m21 21-4.35-4.35" />
                    <path d="M8 11h6" />
                    <path d="M11 8v6" />
                  </svg>
                </div>
                <strong>ابدأ البحث</strong>
                <p>
                  اكتب وصفاً لما تبحث عنه في الفيديو أو اختر تصنيفاً من القائمة
                  لعرض النتائج المتوقعة.
                </p>
              </div>
            </div>
          )}
        </div>

        <div className="studio-block">
          <div className="search-capabilities-head">
            <p className="section-kicker">الإمكانيات القادمة</p>
            <h2>ماذا سيشمل البحث الذكي عند اكتماله؟</h2>
          </div>
          <div className="capabilities-grid">
            {capabilities.map((cap) => (
              <div key={cap.title} className="capability-card">
                <div className="capability-icon">{cap.icon}</div>
                <div>
                  <strong>{cap.title}</strong>
                  <p>{cap.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}

const capabilities = [
  {
    icon: "🔍",
    title: "بحث بالوصف النصي",
    desc: "اكتب \"شخص يحمل حقيبة\" أو \"سيارة توقف سريعاً\" — النظام يجد المقطع المناسب.",
  },
  {
    icon: "🏷️",
    title: "تصنيف تلقائي للمشاهد",
    desc: "يصنف الفيديو تلقائياً إلى مشاهد: حركة مرور، نشاط بشري، فراغ، أحداث ليلية.",
  },
  {
    icon: "⏱️",
    title: "اقتراح أزمنة دقيقة",
    desc: "يحدد الوقت الدقيق للحدث بثقة عالية، مع إمكانية معاينة 10 ثوانٍ قبل الحدث.",
  },
  {
    icon: "🧠",
    title: "نماذج Vision-Language",
    desc: "يستخدم أحدث نماذج الرؤية واللغة (مثل CLIP، Florence-2) لفهم دلالي حقيقي.",
  },
];
