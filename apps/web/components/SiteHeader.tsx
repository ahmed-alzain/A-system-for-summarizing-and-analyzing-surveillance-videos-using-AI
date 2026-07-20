import Link from "next/link";

const navigation = [
  { href: "/", label: "الرئيسية" },
  { href: "/summarization", label: "تلخيص الفيديو" },
  { href: "/crowd-counting", label: "عد الحشود" },
  { href: "/video-search", label: "البحث في الفيديو" },
  { href: "/#about-project", label: "عن المشروع" },
];

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="site-header__brand">
        <img
          src="https://www.isu.edu.sy/images/logo.jpg"
          alt="شعار جامعة الشام العالمية"
          className="site-header__logo"
        />
        <div>
          <strong>جامعة الشام العالمية</strong>
          <span>منصة تحليل فيديوهات المراقبة بالذكاء الاصطناعي</span>
        </div>
      </div>

      <nav className="site-header__nav" aria-label="التنقل الرئيسي">
        {navigation.map((item) => (
          <Link key={item.href} href={item.href} className="site-header__link">
            {item.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
