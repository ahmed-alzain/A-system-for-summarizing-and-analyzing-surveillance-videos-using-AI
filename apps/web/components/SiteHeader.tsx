"use client";

import { useCallback } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { ThemeToggle } from "./ThemeToggle";

const navigation = [
  { href: "/", label: "الرئيسية" },
  { href: "/summarization", label: "تلخيص الفيديو" },
  { href: "/crowd-counting", label: "عد الحشود" },
  { href: "/video-search", label: "البحث في الفيديو" },
];

const navIcons: Record<string, string> = {
  "/": "🏠",
  "/summarization": "📋",
  "/crowd-counting": "👥",
  "/video-search": "🔍",
};

export function SiteHeader() {
  const pathname = usePathname();

  const isActive = useCallback(
    (href: string) => {
      if (href.startsWith("/#")) return false;
      return pathname === href;
    },
    [pathname],
  );

  return (
    <>
      <header className="site-header" role="banner">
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

        {/* Desktop navigation */}
        <nav className="site-header__nav" aria-label="التنقل الرئيسي">
          {navigation.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`site-header__link site-header__link--desktop ${isActive(item.href) ? "site-header__link--active" : ""}`}
              aria-current={isActive(item.href) ? "page" : undefined}
            >
              {item.label}
            </Link>
          ))}
          <div className="site-header__actions">
            <ThemeToggle />
          </div>
        </nav>
      </header>

      {/* Bottom Navigation Bar — mobile only */}
      <nav className="bottom-nav" aria-label="التنقل السفلي للجوال">
        {navigation.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`bottom-nav__link ${isActive(item.href) ? "bottom-nav__link--active" : ""}`}
            aria-current={isActive(item.href) ? "page" : undefined}
          >
            <span className="bottom-nav__icon">{navIcons[item.href] ?? "•"}</span>
            <span className="bottom-nav__label">{item.label}</span>
          </Link>
        ))}
      </nav>
    </>
  );
}
