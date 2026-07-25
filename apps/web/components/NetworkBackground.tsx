"use client";

import { useEffect, useRef } from "react";

type Theme = "dark" | "light";

/**
 * Returns the current theme from <html data-theme="...">.
 * Falls back to "dark" if the attribute isn't set yet.
 */
function getTheme(): Theme {
  if (typeof document === "undefined") return "dark";
  return (document.documentElement.getAttribute("data-theme") as Theme) ?? "dark";
}

export function NetworkBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animationFrameId: number;
    let particles: Particle[] = [];
    
    // Mouse tracking
    let mouse = {
      x: -1000,
      y: -1000,
      radius: 200
    };

    const getParticleCount = () => {
      if (window.innerWidth < 768) return 60;
      return 150;
    };
    
    const maxDistance = 180;

    /** Colours adjusted by theme */
    function particleColor(alpha: number, theme: Theme) {
      return theme === "light"
        ? `rgba(31, 119, 210, ${alpha})`        // blue for light bg
        : `rgba(76, 163, 255, ${alpha})`;
    }

    function lineColor(alpha: number, theme: Theme) {
      return theme === "light"
        ? `rgba(31, 119, 210, ${alpha})`         // blue for light lines
        : `rgba(76, 163, 255, ${alpha})`;
    }

    function lineColorEnd(alpha: number, theme: Theme) {
      return theme === "light"
        ? `rgba(31, 119, 210, ${alpha})`          // same blue for light
        : `rgba(111, 247, 242, ${alpha})`;      // original cyan for dark
    }

    class Particle {
      x: number;
      y: number;
      vx: number;
      vy: number;
      radius: number;
      baseAlpha: number;
      baseX: number;
      baseY: number;

      constructor(canvasWidth: number, canvasHeight: number) {
        this.x = Math.random() * canvasWidth;
        this.y = Math.random() * canvasHeight;
        this.baseX = this.x;
        this.baseY = this.y;
        this.vx = (Math.random() - 0.5) * 0.8;
        this.vy = (Math.random() - 0.5) * 0.8;
        this.radius = Math.random() * 1.8 + 0.6;   // slightly bigger dots
        this.baseAlpha = Math.random() * 0.5 + 0.4; // 0.4…0.9 (was 0.3…0.8)
      }

      update(canvasWidth: number, canvasHeight: number) {
        // Move
        this.x += this.vx;
        this.y += this.vy;

        // Bounce
        if (this.x < 0 || this.x > canvasWidth) this.vx *= -1;
        if (this.y < 0 || this.y > canvasHeight) this.vy *= -1;
        
        // Mouse interaction
        let dx = mouse.x - this.x;
        let dy = mouse.y - this.y;
        let distance = Math.sqrt(dx * dx + dy * dy);
        
        if (distance < mouse.radius) {
          const forceDirectionX = dx / distance;
          const forceDirectionY = dy / distance;
          const force = (mouse.radius - distance) / mouse.radius;
          const directionX = forceDirectionX * force * 1.5;
          const directionY = forceDirectionY * force * 1.5;
          
          this.x -= directionX;
          this.y -= directionY;
        }
      }

      draw(ctx: CanvasRenderingContext2D, theme: Theme) {
        ctx.beginPath();
        ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
        ctx.fillStyle = particleColor(this.baseAlpha, theme);
        ctx.fill();
        
        ctx.shadowBlur = 10;
        ctx.shadowColor = theme === "light"
          ? "rgba(31, 119, 210, 0.6)"
          : "rgba(76, 163, 255, 0.8)";
      }
    }

    const init = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
      particles = [];
      const count = getParticleCount();
      for (let i = 0; i < count; i++) {
        particles.push(new Particle(canvas.width, canvas.height));
      }
    };

    const animate = () => {
      if (!ctx || !canvas) return;
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const theme = getTheme();

      for (let i = 0; i < particles.length; i++) {
        particles[i].update(canvas.width, canvas.height);
        ctx.shadowBlur = 0; 

        for (let j = i + 1; j < particles.length; j++) {
          const dx = particles[i].x - particles[j].x;
          const dy = particles[i].y - particles[j].y;
          const distance = Math.sqrt(dx * dx + dy * dy);

          if (distance < maxDistance) {
            ctx.beginPath();
            ctx.moveTo(particles[i].x, particles[i].y);
            ctx.lineTo(particles[j].x, particles[j].y);
            // More opaque lines for prominence
            const opacity = (1 - distance / maxDistance) * 0.85;
            
            const gradient = ctx.createLinearGradient(
              particles[i].x, particles[i].y,
              particles[j].x, particles[j].y
            );
            gradient.addColorStop(0, lineColor(opacity, theme));
            gradient.addColorStop(1, lineColorEnd(opacity, theme));
            
            ctx.strokeStyle = gradient;
            // Thicker lines (was 1)
            ctx.lineWidth = Math.max(1, (1 - distance / maxDistance) * 1.8);
            ctx.stroke();
          }
        }
        
        // Connect to mouse
        const mouseDx = particles[i].x - mouse.x;
        const mouseDy = particles[i].y - mouse.y;
        const mouseDistance = Math.sqrt(mouseDx * mouseDx + mouseDy * mouseDy);
        
        if (mouseDistance < mouse.radius) {
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(mouse.x, mouse.y);
          const mouseOpacity = (1 - mouseDistance / mouse.radius) * 0.8;
          ctx.strokeStyle = theme === "light"
            ? `rgba(31, 119, 210, ${mouseOpacity})`    // blue for light
            : `rgba(160, 92, 195, ${mouseOpacity})`;
          ctx.lineWidth = 2;
          ctx.stroke();
        }

        particles[i].draw(ctx, theme);
      }
      
      animationFrameId = requestAnimationFrame(animate);
    };

    init();
    animate();

    const handleMouseMove = (e: MouseEvent) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
    };
    
    const handleMouseLeave = () => {
      mouse.x = -1000;
      mouse.y = -1000;
    };

    let resizeTimeout: ReturnType<typeof setTimeout>;
    const handleResize = () => {
      clearTimeout(resizeTimeout);
      resizeTimeout = setTimeout(() => {
        init();
      }, 200);
    };

    window.addEventListener("mousemove", handleMouseMove);
    window.addEventListener("mouseleave", handleMouseLeave);
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseleave", handleMouseLeave);
      window.removeEventListener("resize", handleResize);
      cancelAnimationFrame(animationFrameId);
      clearTimeout(resizeTimeout);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      style={{
        position: "fixed",
        top: 0,
        left: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
        zIndex: -1,
        opacity: 0.8,
      }}
    />
  );
}
