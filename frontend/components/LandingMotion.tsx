"use client";

import { useEffect, useRef } from "react";

export function LandingMotion() {
  const barRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const revealTargets = Array.from(
      document.querySelectorAll<HTMLElement>("[data-reveal]")
    );

    if (prefersReduced) {
      revealTargets.forEach((el) => el.setAttribute("data-revealed", "true"));
      return;
    }

    const revealVisible = () => {
      revealTargets.forEach((el) => {
        if (el.getAttribute("data-revealed") === "true") return;
        const rect = el.getBoundingClientRect();
        if (rect.top <= window.innerHeight + 60) {
          el.setAttribute("data-revealed", "true");
        }
      });
    };

    const updateBar = () => {
      const bar = barRef.current;
      if (!bar) return;
      const doc = document.documentElement;
      const maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      const ratio = Math.min(1, Math.max(0, window.scrollY / maxScroll));
      bar.style.transform = `scaleX(${ratio})`;
      revealVisible();
    };

    updateBar();
    window.addEventListener("scroll", updateBar, { passive: true });
    window.addEventListener("resize", updateBar, { passive: true });

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.setAttribute("data-revealed", "true");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.04, rootMargin: "0px 0px -10px 0px" }
    );

    revealTargets.forEach((el) => observer.observe(el));

    return () => {
      window.removeEventListener("scroll", updateBar);
      window.removeEventListener("resize", updateBar);
      observer.disconnect();
    };
  }, []);

  return (
    <div
      ref={barRef}
      aria-hidden="true"
      style={{
        position: "fixed",
        top: 0,
        left: 0,
        right: 0,
        height: "4px",
        background: "var(--amber)",
        transformOrigin: "left center",
        transform: "scaleX(0)",
        zIndex: 90,
        pointerEvents: "none",
      }}
    />
  );
}
