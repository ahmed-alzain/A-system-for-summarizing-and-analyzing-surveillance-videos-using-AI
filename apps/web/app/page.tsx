"use client";

import { useCallback, useRef, useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, Zap, Sparkles, Brain, Video, Bell, Search, Clock, BarChart3 } from "lucide-react";

import { SiteHeader } from "@/components/SiteHeader";
import { ScrollReveal } from "@/components/ScrollReveal";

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
    meta: "واجهة تشغيلية الآن",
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
  const [scrollY, setScrollY] = useState(0);

  const handleScroll = useCallback(() => {
    setScrollY(window.scrollY);
  }, []);

  useEffect(() => {
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, [handleScroll]);

  // Parallax transforms
  const glowOneY = scrollY * 0.08;
  const glowTwoY = scrollY * -0.06;
  const heroY = scrollY * 0.03;

  // Tilt card + ripple effect handler
  useEffect(() => {
    let rafId: number;

    function handleTilt(e: MouseEvent) {
      rafId = requestAnimationFrame(() => {
        const cards = document.querySelectorAll<HTMLElement>(".tilt-card");
        for (const card of cards) {
          const rect = card.getBoundingClientRect();
          const x = ((e.clientX - rect.left) / rect.width) * 100;
          const y = ((e.clientY - rect.top) / rect.height) * 100;
          card.style.setProperty("--mouse-x", `${x}%`);
          card.style.setProperty("--mouse-y", `${y}%`);

          // Subtle 3D rotation
          const rotateX = ((y - 50) / 50) * -3;
          const rotateY = ((x - 50) / 50) * 3;
          card.style.transform = `perspective(800px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) scale(1.01)`;
        }
      });
    }

    function resetTilt() {
      cancelAnimationFrame(rafId);
      const cards = document.querySelectorAll<HTMLElement>(".tilt-card");
      for (const card of cards) {
        card.style.transform = "";
      }
    }

    // Ripple effect on buttons
    function handleRipple(e: MouseEvent) {
      const btn = (e.currentTarget as HTMLElement);
      const rect = btn.getBoundingClientRect();
      const rippleEl = document.createElement("span");
      rippleEl.className = "ripple";
      const size = Math.max(rect.width, rect.height);
      rippleEl.style.width = `${size}px`;
      rippleEl.style.height = `${size}px`;
      rippleEl.style.left = `${e.clientX - rect.left - size / 2}px`;
      rippleEl.style.top = `${e.clientY - rect.top - size / 2}px`;
      btn.appendChild(rippleEl);
      rippleEl.addEventListener("animationend", () => rippleEl.remove());
    }

    document.addEventListener("mousemove", handleTilt, { passive: true });
    document.addEventListener("mouseleave", resetTilt, { passive: true });

    // Attach ripple to buttons
    const buttons = document.querySelectorAll<HTMLElement>(
      ".primary-cta, .secondary-cta, .upload-button, .search-submit-btn"
    );
    for (const btn of buttons) {
      btn.style.position = "relative";
      btn.style.overflow = "hidden";
      btn.addEventListener("click", handleRipple);
    }

    return () => {
      document.removeEventListener("mousemove", handleTilt);
      document.removeEventListener("mouseleave", resetTilt);
      for (const btn of buttons) {
        btn.removeEventListener("click", handleRipple);
      }
    };
  }, []);

  return (
    <main className="ai-page">
      {/* Parallax Glow Layers */}
      <div
        className="ai-page__glow ai-page__glow--one"
        style={{ transform: `translateY(${glowOneY}px)` }}
      />
      <div
        className="ai-page__glow ai-page__glow--two"
        style={{ transform: `translateY(${glowTwoY}px)` }}
      />

      <section className="hero-shell" style={{ transform: `translateY(${-heroY}px)` }}>
        <SiteHeader />

        <div className="hero-bento">
          <section className="hero-bento__main glass-card glass-card--hero tilt-card">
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

          <aside className="hero-bento__status glass-card tilt-card">
            <div className="status-badge">المنظومة المتكاملة</div>
            <h2>أنظمة التحليل الذكي الثلاثة</h2>
            <div className="signal-list">
              <div className="signal-item">
                <span>01</span>
                <div>
                  <strong>التلخيص الذكي للفيديوهات</strong>
                  <p>اختصار تسجيلات المراقبة الطويلة واقتطاع الفترات النشطة فقط لتقليل وقت المراجعة.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>02</span>
                <div>
                  <strong>تحليل وعدّ الحشود</strong>
                  <p>رصد التجمعات وتتبع حركة الأشخاص وتنبيه النظام عند تجاوز الكثافة الآمنة.</p>
                </div>
              </div>
              <div className="signal-item">
                <span>03</span>
                <div>
                  <strong>البحث الوصفي والمعنوي</strong>
                  <p>البحث السريع داخل مقاطع الفيديو باستخدام وصف نصي أو صور استعلامية مباشرة.</p>
                </div>
              </div>
            </div>
          </aside>

          <article className="hero-bento__metric glass-card tilt-card">
            <span className="metric-label">مكونات النظام</span>
            <strong>تلخيص + عد حشود + بحث</strong>
            <p>ثلاث وحدات تشغيلية متكاملة: تلخيص ذكي، عدّ آني للحشود، وبحث وصفي في محتوى الفيديو.</p>
          </article>

          <article className="hero-bento__metric glass-card tilt-card">
            <span className="metric-label">التقنيات الأساسية</span>
            <strong>YOLOX + ByteTrack + CUDA 13</strong>
            <p>كشف وتتبع الأشخاص عبر GPU محلي (NVIDIA CUDA 13) دون الحاجة لاتصال بالإنترنت أو خدمات سحابية.</p>
          </article>
        </div>
      </section>

      <ScrollReveal>
        <section id="about-project" className="content-section">
          <div className="section-heading">
            <p className="section-kicker">حول النظام</p>
            <h2>حل متكامل لتحليل كاميرات المراقبة بتقنيات الذكاء الاصطناعي</h2>
          </div>

          <div className="overview-grid">
            <article className="overview-panel glass-card tilt-card">
              <div>
                <h3 className="overview-panel__title">
                  <AlertTriangle className="overview-icon" size={22} /> المشكلة
                </h3>
                <p>
                  ساعات طويلة من تسجيلات المراقبة يواجهها المشرفون يومياً دون الوقت الكافي لمراجعتها بالكامل، مما يؤدي لضياع الأحداث الهامة وسط ساعات من اللقطات الخالية من الحركة.
                </p>
              </div>
              <ul className="overview-bullets">
                <li>ضياع الوقت في المراجعة اليدوية الشاقة</li>
                <li>تأخر الاستجابة للحوادث والأحداث المشبوهة</li>
                <li>صعوبة البحث والوصول للمشاهد المطلوبة</li>
              </ul>
            </article>

            <article className="overview-panel glass-card tilt-card">
              <div>
                <h3 className="overview-panel__title">
                  <Zap className="overview-icon" size={22} /> الحل الذكي
                </h3>
                <p>
                  منصة متطورة تعتمد الرؤية الحاسوبية والتعلم العميق لتحليل الفيديو آنياً، استخراج اللحظات النشطة، عد الحشود، والبحث المباشر بالوصف النصي والصوري.
                </p>
              </div>
              <ul className="overview-bullets overview-bullets--solution">
                <li>اختصار ساعات المراقبة إلى دمج نشط في دقائق</li>
                <li>تحليل دقيق وتلقائي لكثافة وأعداد الحشود</li>
                <li>استعلام دلالي مباشر بالكلمات والصور</li>
              </ul>
            </article>

            <article className="overview-panel glass-card tilt-card">
              <div>
                <h3 className="overview-panel__title">
                  <Sparkles className="overview-icon" size={22} /> مميزات النظام
                </h3>
                <p>
                  تقنيات موحدة تعمل محلياً بالكامل لتقديم أعلى مستويات الكفاءة والخصوصية والأداء.
                </p>
              </div>
              <ul className="overview-bullets overview-bullets--features">
                <li>معالجة محلية بالكامل على GPU بدون سحابة</li>
                <li>اكتشاف تلقائي للأحداث والأنشطة المهمة</li>
                <li>خوارزميات YOLOX + ByteTrack + VLM</li>
                <li>واجهات تشغيلية تفاعلية وسهلة الاستخدام</li>
              </ul>
            </article>
          </div>
        </section>
      </ScrollReveal>

      <section className="content-section">
        <ScrollReveal>
          <div className="section-heading">
            <p className="section-kicker">الوحدات التشغيلية</p>
            <h2>ثلاث واجهات متكاملة تغطي دورة حياة تحليل فيديوهات المراقبة</h2>
          </div>
        </ScrollReveal>

        <div className="feature-grid-modern">
          {featureCards.map((card, index) => (
            <ScrollReveal key={card.title} delay={index * 120}>
              <article className="feature-panel glass-card tilt-card">
                <span className="feature-index">0{index + 1}</span>
                <h3>{card.title}</h3>
                <p>{card.body}</p>
                <div className="feature-footer">
                  <span>{card.meta}</span>
                  <Link href={card.href}>الدخول إلى الواجهة</Link>
                </div>
              </article>
            </ScrollReveal>
          ))}
        </div>
      </section>

      <ScrollReveal>
        <section id="future-work" className="content-section">
          <div className="future-roadmap glass-card tilt-card">
            <div className="future-roadmap__header">
              <span className="section-kicker">خارطة الطريق والتطلعات المستقبلية</span>
              <h2>الجيل القادم من أنظمة المراقبة والتحليل الذكي</h2>
              <p>
                نستهدف توسيع قدرات المنصة وتطوير النظام مستقبلاً ليشمل أدوات تحليلية متقدمة وتكاملاً شاملاً لشبكات الكاميرات المباشرة.
              </p>
            </div>

            <div className="future-roadmap__grid">
              <div className="future-card">
                <div className="future-card__icon">
                  <Brain size={32} />
                </div>
                <h3>تحليل السلوك غير الطبيعي</h3>
                <p>
                  كشف وتحديد الأنشطة والسلوكيات الشاذة تلقائياً في مشاهد الفيديو، ومراقبة الحركة غير المعتادة أو التجمعات المشبوهة بدقة.
                </p>
              </div>

              <div className="future-card">
                <div className="future-card__icon">
                  <Video size={32} />
                </div>
                <h3>دعم عدة كاميرات بالواجهة</h3>
                <p>
                  إدارة وعرض بث متزامن لشبكات كاميرات متعددة في واجهة موحدة مع التنقل الذكي والربط بين مختلف المواقع.
                </p>
              </div>

              <div className="future-card">
                <div className="future-card__icon">
                  <Bell size={32} />
                </div>
                <h3>التنبيهات الآلية</h3>
                <p>
                  توليد وإرسال إشعارات فورية آلياً عند اكتشاف حالات طارئة، اقتحام المناطق المحظورة، أو رصد أنماط حركة مشبوهة.
                </p>
              </div>

              <div className="future-card">
                <div className="future-card__icon">
                  <Search size={32} />
                </div>
                <h3>الاستعلامات المركبة</h3>
                <p>
                  تنفيذ بحث متقدم يدمج عدة معايير وشروط دلالية (مثل نوع الكائن، اللون، الحركة، والموقع) للوصول الدقيق للقطات.
                </p>
              </div>

              <div className="future-card">
                <div className="future-card__icon">
                  <Clock size={32} />
                </div>
                <h3>الفلاتر الزمنية</h3>
                <p>
                  تصفية وتحليل مقاطع الفيديو بناءً على نطاقات زمنية مرنة وساعات الذروة والأحداث المتعاقبة لتسريع التحقيق.
                </p>
              </div>

              <div className="future-card">
                <div className="future-card__icon">
                  <BarChart3 size={32} />
                </div>
                <h3>لوحات التحليل التفاعلية</h3>
                <p>
                  عرض بيانات ومؤشرات الأداء عبر لوحات القيادة ورسوم بيانية تفاعلية حية تستعرض أنماط الحركة وتكرار الأحداث بوضوح.
                </p>
              </div>
            </div>
          </div>
        </section>
      </ScrollReveal>
    </main>
  );
}

