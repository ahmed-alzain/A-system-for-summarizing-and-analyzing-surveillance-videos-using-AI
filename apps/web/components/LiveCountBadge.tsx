"use client";

import { useEffect, useRef, useState } from "react";

type LiveCountBadgeProps = {
  /** The current count to display */
  count?: number;
  /** Whether the badge is in "live" mode (pulsing dot) */
  isLive?: boolean;
  /** Label to show */
  label?: string;
};

/**
 * An animated live count badge — pulsing red dot + animated counter.
 * The counter animates up/down when the number changes.
 */
export function LiveCountBadge({
  count = 0,
  isLive = false,
  label,
}: LiveCountBadgeProps) {
  const [displayCount, setDisplayCount] = useState(count);
  const [isAnimating, setIsAnimating] = useState(false);
  const prevCountRef = useRef(count);

  useEffect(() => {
    if (prevCountRef.current === count) return;

    // Animate the number change
    setIsAnimating(true);
    const from = prevCountRef.current;
    const diff = count - from;
    const steps = Math.min(Math.abs(diff), 20);
    const duration = 300; // ms
    const stepDuration = duration / Math.max(steps, 1);
    let currentStep = 0;

    const interval = setInterval(() => {
      currentStep++;
      const progress = currentStep / steps;
      const currentVal = Math.round(from + diff * progress);
      setDisplayCount(currentVal);

      if (currentStep >= steps) {
        clearInterval(interval);
        setDisplayCount(count);
        setIsAnimating(false);
      }
    }, stepDuration);

    prevCountRef.current = count;
    return () => clearInterval(interval);
  }, [count]);

  return (
    <div className={`live-badge ${isLive ? "live-badge--active" : ""}`}>
      <div className="live-badge__dot-group">
        <span className={`live-badge__dot ${isLive ? "live-badge__dot--live" : ""}`} />
        {isLive && <span className="live-badge__pulse-ring" />}
      </div>

      <div className="live-badge__info">
        {label && <span className="live-badge__label">{label}</span>}
        <span
          className={`live-badge__count ${isAnimating ? "live-badge__count--animating" : ""}`}
        >
          {displayCount}
        </span>
      </div>
    </div>
  );
}
