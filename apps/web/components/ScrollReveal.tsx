"use client";

import { type ReactNode } from "react";
import { useInView } from "@/lib/useInView";

type ScrollRevealProps = {
  children: ReactNode;
  className?: string;
  /** Animation direction: up (default), left, right, scale */
  variant?: "up" | "left" | "right" | "scale";
  /** Delay in ms before revealing */
  delay?: number;
  /** Only reveal once (default: true) */
  once?: boolean;
};

/**
 * Wraps content with a scroll-triggered fade-in animation.
 * Uses IntersectionObserver for performant detection.
 */
export function ScrollReveal({
  children,
  className = "",
  variant = "up",
  delay = 0,
  once = true,
}: ScrollRevealProps) {
  const [ref, isVisible] = useInView<HTMLDivElement>({ once });

  const variantClass =
    variant === "left"
      ? "reveal--left"
      : variant === "right"
        ? "reveal--right"
        : variant === "scale"
          ? "reveal--scale"
          : "";

  return (
    <div
      ref={ref}
      className={`reveal ${variantClass} ${isVisible ? "reveal--visible" : ""} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}
