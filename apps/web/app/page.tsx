import Link from "next/link";

import { SiteHeader } from "@/components/SiteHeader";

const featureCards = [
  {
    title: "تلخيص فيديو المراقبة",
    body: "رفع الفيديو، اكتشاف اللحظات ذات القيمة، وإرجاع نسخة مختصرة جاهزة للمراجعة.",
    meta: "واجهة تشغيلية الآن",
    href: "/summarization",
  },
  {
    title: "عدّ الحشود",
    body: "قراءة كثافة المشهد البشري وإبراز التغيرات في عدد الأشخاص داخل اللقطة.",
    meta: "واجهة تشغيلية الآن",
    href: "/crowd-counting",
  },
  {
    title: "البحث داخل الفيديو",
    body: "الوصول إلى المقاطع اعتمادًا على وصف نصي أو حدث مرئي بدل البحث اليدوي الطويل.",
    meta: "واجهة تجريبية — قيد التطوير",
    href: "/video-search",
  },
];

const highlights = [
  "تقليص وقت مراجعة تسجيلات المراقبة من ساعات إلى دقائق",
  "اكتشاف تلقائي للأحداث الهامة والحركات المشبوهة",
  "معالجة محلية بالكامل على GPU — بدون اشتراكات سحابية",
  "قابلية للتوسع: تلخيص ← عد حشود ← بحث ذكي داخل الفيديو",
];

export default function HomePage() {
  return (
    <main className="ai-page">
      <div className="ai-page__glow ai-page__glow--one" />
      <div className="ai-page__glow ai-page__glow--two" />

      <section className="hero-shell">
        <SiteHeader />

        <div className="hero-bento">
          <section className="hero-bento__main glass-card glass-card--hero">
            <div className="eyebrow-row">
              <span className="eyebrow-pill">مشروع تخرج</span>
              <span className="eyebrow-meta">كلية الهندسة · قسم المعلوماتية</span>
            </div>

            <h1 className="display-title">
              نظام ذكي لتلخيص وتحليل فيديوهات المراقبة بالذكاء الاصطناعي
            </h1>

            <p className="lead-copy">
              يعالج النظام تسجيلات كاميرات المراقبة عبر تقنيات الرؤية الحاسوبية
              والتعلم العميق لاستخراج المقاطع المهمة، وتحديد كثافة الحشود،
              والبحث عن الأحداث بناءً على وصف نصي — كل ذلك محلياً على GPU
              بدون الحاجة لخدمات سحابية.
            </p>

            <div className="hero-actions">
              <Link href="/summarization" className="primary-cta">
                افتح واجهة التلخيص
              </Link>
              <Link href="#about-project" className="secondary-cta">
                استكشف الفكرة
              </Link>
            </div>
          </section>

          <aside className="hero-bento__status glass-card">
            <div className="status-badge">النظام قيد التشغيل</div>
            <h2>سير عمل معالجة الفيديو</h2>
            <div className="signal-list">
              <div className="signal-item">
                <span>01</span>
                <div>
                  <strong>استقبال الملف</strong>
                  <p>رفع الفيديو وعرض معاينة مباشرة قبل المعالجة.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>02</span>
                <div>
                  <strong>تحليل الحركة</strong>
                  <p>كشف الفروق بين الإطارات باستخدام GPU لتحديد المقاطع النشطة.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>03</span>
                <div>
                  <strong>استخراج النتيجة</strong>
                  <p>توليد الفيديو المختصر وعرض الخط الزمني للمقاطع المستخرجة.</p>
                </div>
              </div>
            </div>
          </aside>

          <article className="hero-bento__metric glass-card">
            <span className="metric-label">مكونات النظام</span>
            <strong>تلخيص + عد حشود + بحث</strong>
            <p>ثلاث وحدات تشغيلية متكاملة: تلخيص ذكي، عدّ آني للحشود، وبحث وصفي في محتوى الفيديو.</p>
          </article>

          <article className="hero-bento__metric glass-card">
            <span className="metric-label">التقنيات الأساسية</span>
            <strong>YOLOX + ByteTrack + CUDA 13</strong>
            <p>كشف وتتبع الأشخاص عبر GPU محلي (NVIDIA CUDA 13) دون الحاجة لاتصال بالإنترنت أو خدمات سحابية.</p>
          </article>
        </div>
      </section>

      <section id="about-project" className="content-section">
        <div className="section-heading">
          <p className="section-kicker">حول النظام</p>
          <h2>حل متكامل لتحليل كاميرات المراقبة بتقنيات الذكاء الاصطناعي</h2>
        </div>

        <div className="overview-grid">
          <article className="overview-panel glass-card">
            <h3>المشكلة</h3>
            <p>
              ساعات طويلة من تسجيلات المراقبة لا يملك المشرفون الوقت الكافي
              لمراجعتها بالكامل. الأحداث الهامة تضيع بين ساعات من اللقطات الخالية من الحركة.
            </p>
          </article>

          <article className="overview-panel glass-card">
            <h3>الحل</h3>
            <p>
              نظام يستخدم الرؤية الحاسوبية والتعلم العميق لتحليل الفيديو آنياً،
              استخراج المقاطع النشطة، عدّ الحشود، والسماح بالبحث عن الأحداث
              باستخدام وصف نصي بسيط.
            </p>
          </article>

          <article className="overview-panel glass-card overview-panel--list">
            <h3>مميزات النظام</h3>
            <ul>
              {highlights.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        </div>
      </section>

      <section className="content-section">
        <div className="section-heading">
          <p className="section-kicker">الوحدات التشغيلية</p>
          <h2>ثلاث واجهات متكاملة تغطي دورة حياة تحليل فيديوهات المراقبة</h2>
        </div>

        <div className="feature-grid-modern">
          {featureCards.map((card, index) => (
            <article key={card.title} className="feature-panel glass-card">
              <span className="feature-index">0{index + 1}</span>
              <h3>{card.title}</h3>
              <p>{card.body}</p>
              <div className="feature-footer">
                <span>{card.meta}</span>
                <Link href={card.href}>الدخول إلى الواجهة</Link>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section id="future-work" className="content-section content-section--compact">
        <div className="future-banner glass-card glass-card--inverse">
          <p className="section-kicker">التطوير المستقبلي</p>
          <h2>نعمل على إضافة البحث الدلالي المتقدم باستخدام نماذج الرؤية واللغة (VLM) لفهم أعمق لمحتوى الفيديو وتصنيف الأحداث تلقائياً.</h2>
        </div>
      </section>
    </main>
  );
}
