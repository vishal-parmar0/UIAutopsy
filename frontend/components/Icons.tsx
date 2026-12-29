import React from "react";

interface IconProps {
  size?: number;
  className?: string;
}

export function BrandMark({
  size = 28,
  className,
}: {
  variant?: "coral" | "dark";
  size?: number;
  className?: string;
}) {
  return (
    <span
      className={className}
      style={{
        display: "inline-flex",
        width: size,
        height: size,
        flexShrink: 0,
        alignItems: "center",
        justifyContent: "center",
      }}
      aria-hidden="true"
    >
      <img
        src="/logo-dark.png"
        alt=""
        width={size}
        height={size}
        className="brand-logo-dark"
        style={{ width: size, height: size, objectFit: "contain" }}
      />
      <img
        src="/logo-light.png"
        alt=""
        width={size}
        height={size}
        className="brand-logo-light"
        style={{ width: size, height: size, objectFit: "contain" }}
      />
    </span>
  );
}

/* Crisp inline UI icons matching Stitch Material Symbols Outlined */

export function IconCheckCircle({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M8.5 12.5l2.5 2.5 4.5-5" />
    </svg>
  );
}

export function IconCancel({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M9 9l6 6M15 9l-6 6" />
    </svg>
  );
}

export function IconHelp({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M9.5 9.5a2.5 2.5 0 0 1 5 0c0 1.6-2.5 2-2.5 3.8" />
      <circle cx="12" cy="17" r="0.8" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function IconVisibilityOff({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M3 3l18 18" />
      <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
      <path d="M9.9 5.2A9.7 9.7 0 0 1 12 5c5 0 9 4.5 10 7a11.7 11.7 0 0 1-3.1 4.2M6.2 6.2A11.7 11.7 0 0 0 2 12c1 2.5 5 7 10 7a9.7 9.7 0 0 0 3.9-.8" />
    </svg>
  );
}

export function IconInfo({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5" />
      <circle cx="12" cy="7.5" r="0.8" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function IconRadar({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="4.5" />
      <path d="M12 12l6-6" />
      <circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function IconPlay({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
      <polygon points="7,5 19,12 7,19" />
    </svg>
  );
}

export function IconCopy({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="9" y="9" width="11" height="11" />
      <path d="M5 15H4V4h11v1" />
    </svg>
  );
}

export function IconDownload({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M12 4v11M7 10l5 5 5-5M4 20h16" />
    </svg>
  );
}

export function IconRefresh({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M20 12a8 8 0 1 1-2.3-5.6L20 8.5" />
      <path d="M20 3v5.5h-5.5" />
    </svg>
  );
}

export function IconUpload({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M12 16V5M7 10l5-5 5 5M4 20h16" />
    </svg>
  );
}

export function IconHourglass({ size = 15, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M6 3h12M6 21h12M7 3v4l5 5 5-5V3M7 21v-4l5-5 5 5v4" />
    </svg>
  );
}

export function IconCode({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M9 7l-5 5 5 5M15 7l5 5-5 5" />
    </svg>
  );
}

export function IconSearch({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="11" cy="11" r="6.5" />
      <path d="M16 16l4.5 4.5" />
    </svg>
  );
}

export function IconSettings({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d="M10.25 5.43 L10.38 2.54 L13.62 2.54 L13.75 5.43 L16.82 7.20 L19.38 5.86 L21.01 8.68 L18.57 10.23 L18.57 13.77 L21.01 15.32 L19.38 18.14 L16.82 16.80 L13.75 18.57 L13.62 21.46 L10.38 21.46 L10.25 18.57 L7.18 16.80 L4.62 18.14 L2.99 15.32 L5.43 13.77 L5.43 10.23 L2.99 8.68 L4.62 5.86 L7.18 7.20 Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

export function IconBrowser({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" />
      <path d="M3 9h18" />
    </svg>
  );
}

export function IconClick({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M9 9l10 4-4.5 1.8L12.7 19 9 9z" />
      <path d="M5 5l1.5 1.5M12 3v2M3 12h2" />
    </svg>
  );
}

export function IconDevice({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="7" y="2.5" width="10" height="19" />
      <circle cx="12" cy="18" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function IconMegaphone({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M4 10v4h3l8 4V6l-8 4H4z" />
      <path d="M18 9a4 4 0 0 1 0 6" />
    </svg>
  );
}

export function IconChart({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M4 20h16M7 16v-5M12 16V7M17 16v-8" />
    </svg>
  );
}

export function IconFactCheck({ size = 20, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" />
      <path d="M6.5 9.5h4M6.5 14h4M13 12l2 2 3.5-4" />
    </svg>
  );
}

export function IconShield({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M12 3l8 3.5V12c0 4.8-3.4 8.2-8 9.5C7.4 20.2 4 16.8 4 12V6.5L12 3z" />
      <rect x="9.5" y="11" width="5" height="4.5" fill="currentColor" stroke="none" />
      <path d="M10.5 11V9.5a1.5 1.5 0 0 1 3 0V11" />
    </svg>
  );
}

export function IconClock({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </svg>
  );
}

export function IconSpark({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2L12 3z" />
    </svg>
  );
}

/* 3D Extruded Halftone Question Mark ("?") for FAQ section */
export function Question3D({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 156 176" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <defs>
        <pattern id="ht-q-amber" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#E9B63B" />
          <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.22" />
        </pattern>
        <pattern id="ht-q-coral" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#D45D47" />
          <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.3" />
          <rect x="2" y="2" width="2" height="2" fill="#101010" fillOpacity="0.3" />
        </pattern>
      </defs>
      <g transform="rotate(-11 78 88)">
        {/* Back 3D extruded coral + dark layer */}
        <path
          d="M52 24h56l20 18v34l-22 20H82v18H56V82l24-18h18V50H66v14H40V42l12-18zM56 130h30v28H56v-28z"
          fill="url(#ht-q-coral)"
          stroke="#101010"
          strokeWidth="3.5"
        />
        {/* Depth connectors */}
        <polygon points="108,24 128,42 128,76 106,96 88,80 108,60 108,24" fill="#101010" fillOpacity="0.45" />
        {/* Front 3D amber halftone layer */}
        <path
          d="M38 14h56l18 16v32L90 82H68v18H44V68l22-18h18V38H52v14H28V30l10-16zM44 118h28v26H44v-26z"
          fill="url(#ht-q-amber)"
          stroke="#101010"
          strokeWidth="3.5"
        />
        {/* Top bevel sheen */}
        <rect x="42" y="18" width="48" height="4" fill="#FFF3C4" fillOpacity="0.7" />
        <rect x="48" y="122" width="20" height="4" fill="#FFF3C4" fillOpacity="0.7" />
      </g>
    </svg>
  );
}

/* 3D Extruded Halftone Security Shield + Padlock for FAQ section */
export function Shield3D({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 156 172" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <defs>
        <pattern id="ht-s-cyan" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#7CB5C8" />
          <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.22" />
        </pattern>
        <pattern id="ht-s-violet" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#5A4AE3" />
          <rect x="2" y="2" width="2" height="2" fill="#101010" fillOpacity="0.32" />
        </pattern>
      </defs>
      <g transform="rotate(10 78 86)">
        {/* Back 3D extruded violet layer */}
        <path
          d="M88 22l52 18v52c0 32-24 54-52 66-28-12-52-34-52-66V40l52-18z"
          fill="url(#ht-s-violet)"
          stroke="#101010"
          strokeWidth="3.5"
        />
        {/* Front 3D cyan halftone shield */}
        <path
          d="M72 14l52 18v52c0 32-24 54-52 66-28-12-52-34-52-66V32l52-18z"
          fill="url(#ht-s-cyan)"
          stroke="#101010"
          strokeWidth="3.5"
        />
        {/* Inner stepped frame */}
        <path
          d="M72 28l38 13v41c0 24-17 40-38 50-21-10-38-26-38-50V41l38-13z"
          fill="#162328"
          fillOpacity="0.25"
          stroke="#101010"
          strokeWidth="2.5"
        />
        {/* Raised Padlock */}
        <path d="M58 76V62c0-8 6-14 14-14s14 6 14 14v14" stroke="#101010" strokeWidth="8" fill="none" />
        <path d="M58 76V62c0-8 6-14 14-14s14 6 14 14v14" stroke="#E9B63B" strokeWidth="4" fill="none" />
        <rect x="48" y="74" width="48" height="36" fill="#E9B63B" stroke="#101010" strokeWidth="3.5" />
        <rect x="66" y="84" width="12" height="12" fill="#101010" />
        <rect x="69" y="94" width="6" height="9" fill="#101010" />
        {/* Bevel sheen */}
        <rect x="52" y="78" width="40" height="4" fill="#FFF3C4" fillOpacity="0.7" />
      </g>
    </svg>
  );
}

/* Bottom-left Violet + Amber pixel cluster for FAQ */
export function FaqClusterBL({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 88 88" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="8" y="16" width="12" height="12" fill="#5A4AE3" stroke="#101010" strokeWidth="2" />
      <rect x="20" y="28" width="12" height="12" fill="#E9B63B" stroke="#101010" strokeWidth="2" />
      <rect x="8" y="44" width="12" height="12" fill="#7CB5C8" stroke="#101010" strokeWidth="2" />
      <rect x="36" y="40" width="12" height="12" fill="#5A4AE3" stroke="#101010" strokeWidth="2" />
      <rect x="24" y="56" width="12" height="12" fill="#D45D47" stroke="#101010" strokeWidth="2" />
      <rect x="52" y="60" width="10" height="10" fill="#E9B63B" stroke="#101010" strokeWidth="2" />
    </svg>
  );
}

/* Inline SVG dithered halftone pixel-art infographics (from Stitch LandingPageHalftone.html) */

export function StarburstCyan({ className, solidMobile }: { className?: string; solidMobile?: boolean }) {
  return (
    <svg className={className} viewBox="0 0 144 112" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      {!solidMobile && (
        <defs>
          <pattern id="ht-cyan" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#7CB5C8" />
            <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.22" />
            <rect x="2" y="2" width="2" height="2" fill="#101010" fillOpacity="0.22" />
          </pattern>
        </defs>
      )}
      <polygon points="72,14 82,42 132,20 96,58 118,86 78,74 68,104 54,74 16,90 42,60 18,32 58,42" fill="#101010" />
      <polygon
        points="68,8 78,36 128,14 92,52 114,80 74,68 64,98 50,68 12,84 38,54 14,26 54,36"
        fill={solidMobile ? "#7CB5C8" : "url(#ht-cyan)"}
        stroke="#101010"
        strokeWidth="2"
      />
    </svg>
  );
}

export function LightningAmber({ className, solidMobile }: { className?: string; solidMobile?: boolean }) {
  return (
    <svg className={className} viewBox="0 0 176 224" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      {!solidMobile && (
        <defs>
          <pattern id="ht-amber" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#E9B63B" />
            <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.25" />
            <rect x="2" y="2" width="2" height="2" fill="#101010" fillOpacity="0.25" />
          </pattern>
        </defs>
      )}
      <polygon points="132,18 44,116 86,116 40,170 76,170 34,218 140,122 96,122 148,72 108,72" fill="#101010" />
      <polygon
        points="124,10 36,108 78,108 32,162 68,162 26,210 132,114 88,114 140,64 100,64"
        fill={solidMobile ? "#E9B63B" : "url(#ht-amber)"}
        stroke="#101010"
        strokeWidth="2"
      />
    </svg>
  );
}

export function PixelClusterTopRight({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 80 80" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="48" y="8" width="12" height="12" fill="#101010" />
      <rect x="60" y="20" width="12" height="12" fill="#101010" />
      <rect x="36" y="20" width="12" height="12" fill="#101010" />
      <rect x="48" y="32" width="12" height="12" fill="#101010" />
      <rect x="24" y="32" width="12" height="12" fill="#101010" />
      <rect x="24" y="44" width="12" height="12" fill="#101010" />
      <rect x="12" y="56" width="12" height="12" fill="#101010" />
    </svg>
  );
}

export function PixelClusterBottomLeft({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 80 80" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="8" y="8" width="10" height="10" fill="#101010" />
      <rect x="18" y="18" width="10" height="10" fill="#101010" />
      <rect x="8" y="28" width="10" height="10" fill="#101010" />
      <rect x="28" y="28" width="10" height="10" fill="#101010" />
      <rect x="48" y="28" width="10" height="10" fill="#101010" />
      <rect x="38" y="38" width="10" height="10" fill="#101010" />
      <rect x="38" y="48" width="10" height="10" fill="#101010" />
    </svg>
  );
}

export function PixelBracket({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 96" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="32" y="0" width="32" height="24" fill="#101010" />
      <rect x="16" y="24" width="48" height="24" fill="#101010" />
      <rect x="0" y="48" width="48" height="24" fill="#101010" />
      <rect x="0" y="72" width="32" height="24" fill="#101010" />
    </svg>
  );
}

export function PixelEyeRadar({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 112 80" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <ellipse cx="56" cy="40" rx="44" ry="22" transform="rotate(-14 56 40)" fill="#E9B63B" stroke="#101010" strokeWidth="2" />
      <ellipse cx="56" cy="40" rx="22" ry="11" transform="rotate(-14 56 40)" fill="#7CB5C8" stroke="#101010" strokeWidth="2" />
      <circle cx="56" cy="40" r="6" fill="#E9B63B" stroke="#101010" strokeWidth="2" />
    </svg>
  );
}

export function PixelBug({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 48" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="14" y="14" width="20" height="20" fill="#5A4AE3" stroke="#101010" strokeWidth="2" />
      <rect x="18" y="18" width="4" height="4" fill="#F5F2EB" />
      <rect x="26" y="18" width="4" height="4" fill="#F5F2EB" />
      <rect x="8" y="16" width="6" height="4" fill="#D45D47" />
      <rect x="34" y="16" width="6" height="4" fill="#D45D47" />
      <rect x="8" y="26" width="6" height="4" fill="#D45D47" />
      <rect x="34" y="26" width="6" height="4" fill="#D45D47" />
    </svg>
  );
}

export function CoralCluster({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 80 80" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <rect x="20" y="12" width="10" height="10" fill="#D45D47" />
      <rect x="30" y="22" width="10" height="10" fill="#D45D47" />
      <rect x="10" y="32" width="10" height="10" fill="#D45D47" />
      <rect x="30" y="42" width="10" height="10" fill="#D45D47" />
      <rect x="50" y="32" width="10" height="10" fill="#D45D47" />
      <rect x="20" y="60" width="10" height="10" fill="#D45D47" />
    </svg>
  );
}

export function PixelArrow({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 112 128" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      <defs>
        <pattern id="ht-arrow-amber" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#E9B63B" />
          <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.22" />
        </pattern>
        <pattern id="ht-arrow-coral" width="4" height="4" patternUnits="userSpaceOnUse">
          <rect width="4" height="4" fill="#D45D47" />
          <rect x="2" y="2" width="2" height="2" fill="#101010" fillOpacity="0.22" />
        </pattern>
      </defs>
      <polygon points="36,12 58,12 80,68 98,60 88,118 38,88 56,80" fill="url(#ht-arrow-amber)" stroke="#101010" strokeWidth="2" />
      <polygon points="18,18 40,18 62,74 80,66 70,122 20,94 38,86" fill="url(#ht-arrow-coral)" stroke="#101010" strokeWidth="2" />
    </svg>
  );
}

export function PixelStar({ className, solidMobile }: { className?: string; solidMobile?: boolean }) {
  return (
    <svg className={className} viewBox="0 0 128 128" fill="none" shapeRendering="crispEdges" aria-hidden="true">
      {!solidMobile && (
        <defs>
          <pattern id="ht-star-violet" width="4" height="4" patternUnits="userSpaceOnUse">
            <rect width="4" height="4" fill="#5A4AE3" />
            <rect x="0" y="0" width="2" height="2" fill="#101010" fillOpacity="0.25" />
          </pattern>
        </defs>
      )}
      <polygon points="62,14 78,44 112,48 86,72 94,106 62,88 30,106 38,72 12,48 46,44" fill="#E9B63B" stroke="#101010" strokeWidth="2" />
      <polygon
        points="72,20 88,50 120,54 96,78 104,112 72,94 40,112 48,78 24,54 56,50"
        fill={solidMobile ? "#5A4AE3" : "url(#ht-star-violet)"}
        stroke="#101010"
        strokeWidth="2"
      />
    </svg>
  );
}

/* Workspace UI icons (Canvas, Sidebar, Controls, Detail Panel, Bottom Bar) */

export function IconCanvas({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="3" y="3" width="7" height="7" />
      <rect x="14" y="3" width="7" height="7" />
      <rect x="3" y="14" width="7" height="7" />
      <rect x="14" y="14" width="7" height="7" />
    </svg>
  );
}

export function IconPlus({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" className={className} aria-hidden="true">
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

export function IconMinus({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" className={className} aria-hidden="true">
      <path d="M5 12h14" />
    </svg>
  );
}

export function IconHistory({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
      <path d="M3 3v5h5" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

export function IconFit({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
    </svg>
  );
}

export function IconTidy({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="3" y="4" width="8" height="5" />
      <rect x="13" y="4" width="8" height="5" />
      <rect x="3" y="11" width="8" height="5" />
      <rect x="13" y="11" width="8" height="5" />
      <path d="M3 19h18" />
    </svg>
  );
}

export function IconMinimap({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <rect x="3" y="4" width="18" height="16" />
      <rect x="13" y="12" width="6" height="6" fill="currentColor" stroke="none" />
    </svg>
  );
}

export function IconHome({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M3 11l9-8 9 8" />
      <path d="M5 10v10h14V10" />
    </svg>
  );
}

export function IconClose({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" className={className} aria-hidden="true">
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

export function IconArrowUp({ size = 16, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" className={className} aria-hidden="true">
      <path d="M12 19V5M6 11l6-6 6 6" />
    </svg>
  );
}

export function IconSliders({ size = 18, className }: IconProps) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" className={className} aria-hidden="true">
      <path d="M4 7h10M18 7h2M4 17h4M12 17h8" />
      <rect x="14" y="5" width="4" height="4" />
      <rect x="8" y="15" width="4" height="4" />
    </svg>
  );
}
