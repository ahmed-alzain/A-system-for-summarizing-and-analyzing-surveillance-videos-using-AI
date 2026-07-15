import Link from "next/link";

import { SiteHeader } from "@/components/SiteHeader";
import { CrowdCountingStudio } from "@/features/ai/components/CrowdCountingStudio";

export default function CrowdCountingPage() {
  return (
    <main className="ai-page">
      <div className="ai-page__glow ai-page__glow--one" />
      <div className="ai-page__glow ai-page__glow--two" />

      <section className="hero-shell hero-shell--inner">
        <SiteHeader />

        <div className="studio-hero glass-card" style={{ borderLeft: "3px solid #ff007f" }}>
          <div className="studio-hero__copy">
            <span className="eyebrow-pill" style={{ backgroundColor: "#ff007f", color: "#fff" }}>Crowd Counting Studio</span>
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
            <Link href="/" className="secondary-cta">
              العودة للرئيسية
            </Link>
          </div>
        </div>
      </section>

      <section className="content-section content-section--studio">
        <CrowdCountingStudio />
      </section>
    </main>
  );
}
