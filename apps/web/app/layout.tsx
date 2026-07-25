import { Almarai, Noto_Sans_Arabic } from "next/font/google";

import "../styles/globals.css";
import { Providers } from "./providers";
import { NetworkBackground } from "../components/NetworkBackground";
import { DecorativeCircles } from "../components/DecorativeCircles";

const primaryFont = Almarai({
  subsets: ["arabic"],
  variable: "--font-heading",
  weight: ["300", "400", "700", "800"],
});

const bodyFont = Noto_Sans_Arabic({
  subsets: ["arabic"],
  variable: "--font-body",
  weight: ["300", "400", "500", "600", "700"],
});

export const metadata = {
  title: "منصة جامعة الشام لتحليل فيديوهات المراقبة",
  description:
    "مشروع تخرج لتلخيص وتحليل فيديوهات المراقبة مع قابلية التوسع إلى عدّ الحشود والبحث داخل الفيديو.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ar" dir="rtl" suppressHydrationWarning>
      <head>
        {/* Prevent flash of wrong theme: apply stored theme before paint */}
        <script
          dangerouslySetInnerHTML={{
            __html: `
              (function() {
                try {
                  var theme = localStorage.getItem("surveillance-ui-theme");
                  if (!theme) {
                    theme = window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
                  }
                  document.documentElement.setAttribute("data-theme", theme);
                } catch(e) {}
              })();
            `,
          }}
        />
      </head>
      <body className={`${primaryFont.variable} ${bodyFont.variable}`}>
        <NetworkBackground />
        <DecorativeCircles />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
