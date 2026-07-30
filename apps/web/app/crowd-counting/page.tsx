"use client";

import { SiteHeader } from "@/components/SiteHeader";
import { ScrollReveal } from "@/components/ScrollReveal";
import { RequireAuth } from "@/components/RequireAuth";
import { CrowdCountingStudio } from "@/features/ai/components/CrowdCountingStudio";

export default function CrowdCountingPage() {
  return (
    <RequireAuth>
      <main className="ai-page">
        <div className="ai-page__glow ai-page__glow--one" />
        <div className="ai-page__glow ai-page__glow--two" />

        <section className="hero-shell hero-shell--inner">
          <SiteHeader />

          <div className="studio-hero glass-card studio-hero--crowd">
            <div className="studio-hero__copy">
              <span className="eyebrow-pill eyebrow-pill--crowd">عد الحشود</span>
              <h1 className="display-title display-title--small">
                استوديو متطور لعد الحشود وتتبع الأشخاص في فيديوهات المراقبة
              </h1>
              <p className="lead-copy">
                ارفع مقطع فيديو، ودع خوارزميات YOLOX المتقدمة مع ByteTracker تتولى عملية الكشف والتتبع بدقة متناهية، مع عرض رسوم بيانية تفاعلية لكثافة الحشود.
              </p>
            </div>

            <div className="studio-hero__meta">
              <div className="meta-chip">خوارزميات YOLOX + ByteTracker</div>
              <div className="meta-chip">إحصاءات الحشود الزمنية</div>
              <div className="meta-chip">منحنيات الكثافة البصرية</div>

            </div>
          </div>
        </section>

        <ScrollReveal>
          <section className="content-section content-section--studio">
            <CrowdCountingStudio />
          </section>
        </ScrollReveal>
      </main>
    </RequireAuth>
  );
}
