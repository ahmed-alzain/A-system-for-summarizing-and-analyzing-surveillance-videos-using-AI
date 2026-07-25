"use client";

import { useEffect, useRef, useState } from "react";

/* ── 4 circles with automatic floating animation ──
   Each circle gets a unique phase offset so they move independently,
   creating a calm, organic drift like clouds or underwater.          */
const CIRCLES = [
  { left: "0%",   top: "25%",  size: 480, phase: 0.0, freqX: 0.15, freqY: 0.10, ampX: 18, ampY: 12 },
  { left: "75%",  top: "60%",  size: 420, phase: 1.2, freqX: 0.12, freqY: 0.14, ampX: 14, ampY: 16 },
  { left: "45%",  top: "85%",  size: 360, phase: 2.5, freqX: 0.10, freqY: 0.08, ampX: 20, ampY: 10 },
  { left: "90%",  top: "15%",  size: 300, phase: 3.8, freqX: 0.13, freqY: 0.11, ampX: 12, ampY: 14 },
];

const OPACITIES = [0.50, 0.42, 0.35, 0.28];

export function DecorativeCircles() {
  const [theme, setTheme] = useState<string>("dark");
  const rafRef = useRef<number | null>(null);
  const startTimeRef = useRef<number>(0);
  const mountedRef = useRef(false);
  const [, forceRender] = useState(0);

  useEffect(() => {
    const html = document.documentElement;
    const updateTheme = () => setTheme(html.getAttribute("data-theme") ?? "dark");

    updateTheme();
    const observer = new MutationObserver(updateTheme);
    observer.observe(html, { attributes: true, attributeFilter: ["data-theme"] });

    /* ── Continuous floating animation ── */
    mountedRef.current = true;
    startTimeRef.current = performance.now();

    const animate = () => {
      if (!mountedRef.current) return;
      forceRender((n) => (n + 1) % 1000);
      rafRef.current = requestAnimationFrame(animate);
    };

    rafRef.current = requestAnimationFrame(animate);

    return () => {
      mountedRef.current = false;
      observer.disconnect();
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  if (theme !== "light") return null;

  const elapsed = startTimeRef.current
    ? (performance.now() - startTimeRef.current) / 1000
    : 0;

  return (
    <div style={{ position: "fixed", inset: 0, pointerEvents: "none", zIndex: 0 }}>
      {CIRCLES.map((c, i) => {
        const dx = Math.sin(elapsed * c.freqX + c.phase) * c.ampX;
        const dy = Math.sin(elapsed * c.freqY + c.phase + 0.7) * c.ampY;

        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: c.left,
              top: c.top,
              width: c.size,
              height: c.size,
              borderRadius: "50%",
              background: `radial-gradient(circle at 50% 50%, rgba(31, 119, 210, ${OPACITIES[i]}) 0%, transparent 60%)`,
              transform: `translate(${dx}px, ${dy}px)`,
              willChange: "transform",
            }}
          />
        );
      })}
    </div>
  );
}
