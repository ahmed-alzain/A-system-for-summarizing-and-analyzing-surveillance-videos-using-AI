"use client";

import { useEffect, useRef, useState, useCallback, type RefCallback } from "react";

type UseInViewOptions = {
  threshold?: number;
  rootMargin?: string;
  once?: boolean;
};

/**
 * Custom hook that detects when an element enters the viewport.
 * Uses a callback ref pattern for full React 18 compatibility.
 *
 * Features:
 * - IntersectionObserver for performant detection
 * - Timeout fallback (1.5 s) so content never stays hidden forever
 * - Scroll‑event backup in case IntersectionObserver is unavailable
 * - `once: true` (default) stops observing after first reveal
 */
export function useInView<T extends HTMLElement = HTMLDivElement>(
  options: UseInViewOptions = {},
): [RefCallback<T>, boolean] {
  const { threshold = 0.1, rootMargin = "0px 0px -60px 0px", once = true } = options;
  const [isVisible, setIsVisible] = useState(false);
  const observerRef = useRef<IntersectionObserver | null>(null);
  const elRef = useRef<T | null>(null);
  const isVisibleRef = useRef(false);
  const fallbackTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Helper to mark element as visible ──
  const reveal = useCallback(() => {
    if (isVisibleRef.current) return;
    setIsVisible(true);
    isVisibleRef.current = true;

    // Clean up observer + timer once revealed
    if (observerRef.current) {
      observerRef.current.disconnect();
      observerRef.current = null;
    }
    if (fallbackTimer.current) {
      clearTimeout(fallbackTimer.current);
      fallbackTimer.current = null;
    }
  }, []);

  // ── Fallback #1: timer – reveal after 1.5 s regardless ──
  useEffect(() => {
    if (isVisibleRef.current) return;
    fallbackTimer.current = setTimeout(reveal, 1500);
    return () => {
      if (fallbackTimer.current) {
        clearTimeout(fallbackTimer.current);
        fallbackTimer.current = null;
      }
    };
  }, [reveal]);

  // ── Fallback #2: scroll listener (catches cases IO misses) ──
  // Uses elRef.current at runtime, NOT at setup time, so it works even if
  // the ref callback hasn't set elRef.current yet when this effect runs.
  useEffect(() => {
    if (isVisibleRef.current) return;

    const onScroll = () => {
      const currentEl = elRef.current;
      if (!currentEl) return; // Element not mounted yet — try again on next scroll
      if (isVisibleRef.current) {
        window.removeEventListener("scroll", onScroll);
        return;
      }
      const rect = currentEl.getBoundingClientRect();
      const windowHeight = window.innerHeight;
      // Consider visible if any part is within 100 px of the viewport
      if (rect.top < windowHeight + 100 && rect.bottom > -100) {
        reveal();
        window.removeEventListener("scroll", onScroll);
      }
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    // Check immediately in case the element is already mounted
    onScroll();

    return () => window.removeEventListener("scroll", onScroll);
  }, [reveal]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
        observerRef.current = null;
      }
      if (fallbackTimer.current) {
        clearTimeout(fallbackTimer.current);
        fallbackTimer.current = null;
      }
    };
  }, []);

  // ── Callback ref for IntersectionObserver ──
  const refCallback: RefCallback<T> = useCallback(
    (node: T | null) => {
      // Cleanup previous observer
      if (observerRef.current) {
        observerRef.current.disconnect();
        observerRef.current = null;
      }

      elRef.current = node;

      if (!node) return;
      if (once && isVisibleRef.current) return;

      // Use IntersectionObserver if available
      if (typeof IntersectionObserver !== "undefined") {
        const observer = new IntersectionObserver(
          ([entry]) => {
            if (entry.isIntersecting) {
              reveal();
              if (once) observer.unobserve(node);
            }
          },
          { threshold, rootMargin },
        );
        observer.observe(node);
        observerRef.current = observer;
      } else {
        // IO not available – scroll listener will handle it
        // (it is already set up in the effect above)
        // Force a check now
        const rect = node.getBoundingClientRect();
        const windowHeight = window.innerHeight;
        if (rect.top < windowHeight + 100 && rect.bottom > -100) {
          reveal();
        }
      }
    },
    [threshold, rootMargin, once, reveal],
  );

  return [refCallback, isVisible];
}
