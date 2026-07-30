"use client";

import { SiteHeader } from "@/components/SiteHeader";
import { ScrollReveal } from "@/components/ScrollReveal";
import { RequireAuth } from "@/components/RequireAuth";
import { VideoSearchStudio } from "@/features/ai/components/VideoSearchStudio";

export default function VideoSearchPage() {
  return (
    <RequireAuth>
      <main className="ai-page">
        <div className="ai-page__glow ai-page__glow--one" />
        <div className="ai-page__glow ai-page__glow--two" />

        <section className="hero-shell hero-shell--inner">
          <SiteHeader />

          <div className="studio-hero glass-card studio-hero--search">
            <div className="studio-hero__copy">
              <span className="eyebrow-pill eyebrow-pill--search">
                البحث في الفيديو
              </span>
              <h1 className="display-title display-title--small">
                ابحث داخل مقاطع الفيديو باستخدام الذكاء الاصطناعي
              </h1>
              <p className="lead-copy">
                بدلاً من مشاهدة ساعات من التسجيلات، اكتب وصفاً للحدث الذي تبحث عنه ودع
                النظام يحدد المقطع المناسب تلقائياً في ثوانٍ.
              </p>
            </div>

            <div className="studio-hero__meta">
              <div className="meta-chip">بحث دلالي بالوصف النصي</div>
              <div className="meta-chip">فلترة بالتصنيفات</div>
              <div className="meta-chip">معاينة فورية للنتائج</div>
            </div>
          </div>
        </section>

        <ScrollReveal>
          <section className="content-section content-section--studio">
            <VideoSearchStudio />
          </section>
        </ScrollReveal>
      </main>
    </RequireAuth>
  );
}
