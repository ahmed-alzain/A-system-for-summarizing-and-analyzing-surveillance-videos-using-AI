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
    meta: "ضمن المرحلة القادمة",
    href: "/#future-work",
  },
];

const highlights = [
  "تقليل زمن مراجعة التسجيلات الطويلة",
  "تجهيز بنية قابلة للتوسع للميزات القادمة",
  "واجهة عربية واضحة مناسبة لعرض مشروع التخرج",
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
              منصة ذكية حديثة لتحليل فيديوهات المراقبة واختصار وقت المراجعة
            </h1>

            <p className="lead-copy">
              صُممت هذه المنصة لتمنح فريق المراقبة أو الباحث الأكاديمي واجهة
              عملية وواضحة تبدأ من تلخيص الفيديو، ثم تتوسع إلى عدّ الحشود والبحث
              داخل المحتوى المرئي بمنطق أقرب إلى منتجات الذكاء الاصطناعي الحديثة.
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
            <div className="status-badge">AI Ready</div>
            <h2>التدفق الحالي داخل النظام</h2>
            <div className="signal-list">
              <div className="signal-item">
                <span>01</span>
                <div>
                  <strong>رفع الفيديو</strong>
                  <p>استقبال الملف وعرض معاينة مباشرة.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>02</span>
                <div>
                  <strong>اكتشاف الحركة</strong>
                  <p>قراءة المقاطع المهمة واختيار اللحظات الجديرة بالاحتفاظ.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>03</span>
                <div>
                  <strong>إرجاع الملخص</strong>
                  <p>عرض الفيديو الناتج والزمنيات داخل واجهة واحدة.</p>
                </div>
              </div>
            </div>
          </aside>

          <article className="hero-bento__metric glass-card">
            <span className="metric-label">الحالة الحالية</span>
            <strong>واجهة التلخيص مكتملة</strong>
            <p>الواجهة الأساسية صارت جاهزة لتجربة حقيقية وليس مجرد mockup.</p>
          </article>

          <article className="hero-bento__metric glass-card">
            <span className="metric-label">التقنيات</span>
            <strong>Next.js + FastAPI</strong>
            <p>هيكلية حديثة تسهّل التطوير والعرض الأكاديمي والتوسع المستقبلي.</p>
          </article>
        </div>
      </section>

      <section id="about-project" className="content-section">
        <div className="section-heading">
          <p className="section-kicker">عن المشروع</p>
          <h2>واجهة أكثر وضوحًا، ومشكلة حقيقية نحلّها بطريقة ذكية</h2>
        </div>

        <div className="overview-grid">
          <article className="overview-panel glass-card">
            <h3>الفكرة</h3>
            <p>
              بدل مشاهدة ساعات كاملة من تسجيلات المراقبة، يقوم النظام بتحليل
              الحركة وتوليد نسخة مركّزة على المقاطع ذات الأهمية.
            </p>
          </article>

          <article className="overview-panel glass-card">
            <h3>القيمة</h3>
            <p>
              تقليل الوقت، تسهيل الوصول إلى الأحداث، وتهيئة الأرضية لطبقات تحليل
              إضافية مثل عدّ الحشود والبحث الذكي.
            </p>
          </article>

          <article className="overview-panel glass-card overview-panel--list">
            <h3>لماذا هذا التصميم أفضل؟</h3>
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
          <p className="section-kicker">واجهات المنصة</p>
          <h2>مقسمة بوضوح حتى يفهم الزائر أين يبدأ وما الذي يأتي لاحقًا</h2>
        </div>

        <div className="feature-grid-modern">
          {featureCards.map((card, index) => (
            <article key={card.title} className="feature-panel glass-card">
              <span className="feature-index">0{index + 1}</span>
              <h3>{card.title}</h3>
              <p>{card.body}</p>
              <div className="feature-footer">
                <span>{card.meta}</span>
                <Link href={card.href}>فتح</Link>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section id="future-work" className="content-section content-section--compact">
        <div className="future-banner glass-card glass-card--inverse">
          <p className="section-kicker">التالي في خارطة الطريق</p>
          <h2>بعد تثبيت واجهة التلخيص سنبني واجهتَي عدّ الحشود والبحث داخل الفيديو بنفس المستوى.</h2>
        </div>
      </section>
    </main>
  );
}
