import { Almarai } from "next/font/google";

import "../styles/globals.css";
import { Providers } from "./providers";
import { NetworkBackground } from "../components/NetworkBackground";

const primaryFont = Almarai({
  subsets: ["arabic"],
  variable: "--font-heading",
  weight: ["300", "400", "700", "800"],
});

const bodyFont = primaryFont; // Using Almarai for everything for unity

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
      <body className={`${primaryFont.variable} ${bodyFont.variable}`}>
        <NetworkBackground />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
