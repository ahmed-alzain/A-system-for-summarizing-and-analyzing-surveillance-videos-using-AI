import Link from "next/link";

import { SiteHeader } from "@/components/SiteHeader";
import { ScrollReveal } from "@/components/ScrollReveal";
import { SummarizationStudio } from "@/features/ai/components/SummarizationStudio";

export default function SummarizationPage() {
  return (
    <main className="ai-page">
      <div className="ai-page__glow ai-page__glow--one" />
      <div className="ai-page__glow ai-page__glow--two" />

      <section className="hero-shell hero-shell--inner">
        <SiteHeader />

        <div className="studio-hero glass-card">
          <div className="studio-hero__copy">
            <span className="eyebrow-pill" style={{ backgroundColor: "var(--accent-cyan)", color: "#020810" }}>
              تلخيص بالفيديو
            </span>
            <h1 className="display-title display-title--small">
              واجهة تلخيص حديثة تعطيك الفيديو الأصلي والملخّص في نفس المشهد
            </h1>
            <p className="lead-copy">
              الرفع، الانتظار، ومراجعة النتيجة أصبحت ضمن تجربة واحدة أوضح وأسهل
              للفهم أثناء العرض أو الاستخدام الفعلي.
            </p>
          </div>

          <div className="studio-hero__meta">
            <div className="meta-chip">رفع ملف مباشر</div>
            <div className="meta-chip">حالة معالجة واضحة</div>
            <div className="meta-chip">معاينة نتيجة فورية</div>
            <Link href="/" className="secondary-cta">
              العودة للرئيسية
            </Link>
          </div>
        </div>
      </section>

      <ScrollReveal>
        <section className="content-section content-section--studio">
          <SummarizationStudio />
        </section>
      </ScrollReveal>
    </main>
  );
}
