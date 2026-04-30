import { Changa, Tajawal } from "next/font/google";

import "../styles/globals.css";
import { Providers } from "./providers";

const headingFont = Changa({
  subsets: ["arabic", "latin"],
  variable: "--font-heading",
  weight: ["500", "700", "800"],
});

const bodyFont = Tajawal({
  subsets: ["arabic", "latin"],
  variable: "--font-body",
  weight: ["400", "500", "700"],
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
    <html lang="ar" dir="rtl">
      <body className={`${headingFont.variable} ${bodyFont.variable}`}>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
