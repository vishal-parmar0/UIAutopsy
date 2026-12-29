import type { ReactNode } from "react";

interface IconProps {
  size?: number;
  className?: string;
}

function SvgIcon({
  size = 18,
  className,
  strokeWidth = 2.2,
  children,
}: IconProps & { strokeWidth?: number; children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="square"
      strokeLinejoin="miter"
      className={className}
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

/**
 * Brand logo using the authentic theme-matched PNG marks from UI_REFERENCE_ASSETS.
 * Both render and CSS toggles visibility via .brand-logo-dark / .brand-logo-light
 * to avoid hydration flashes.
 */
export function BrandMark({
  size = 24,
  className,
}: {
  size?: number;
  className?: string;
}) {
  return (
    <>
      <img
        src="/logo-dark.png"
        alt=""
        width={size}
        height={size}
        className={className ? `brand-logo-dark ${className}` : "brand-logo-dark"}
        aria-hidden="true"
      />
      <img
        src="/logo-light.png"
        alt=""
        width={size}
        height={size}
        className={className ? `brand-logo-light ${className}` : "brand-logo-light"}
        aria-hidden="true"
      />
    </>
  );
}

/* Standard UI icons */

export function IconCheckCircle(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <circle cx="12" cy="12" r="9" />
      <path d="m8 12.5 2.7 2.7L16.5 9.4" />
    </SvgIcon>
  );
}

export function IconCancel(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <circle cx="12" cy="12" r="9" />
      <path d="m8.5 8.5 7 7M15.5 8.5l-7 7" />
    </SvgIcon>
  );
}

export function IconHelp(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9.5 9.5a2.5 2.5 0 0 1 5 .3c0 1.7-2.5 2-2.5 3.7" />
      <path d="M12 17h.01" />
    </SvgIcon>
  );
}

export function IconVisibilityOff(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <path d="M3 3l18 18" />
      <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
      <path d="M9.9 5.2A9.8 9.8 0 0 1 12 5c6 0 9.5 7 9.5 7a16.8 16.8 0 0 1-3.1 4.1" />
      <path d="M6.6 6.6C4.1 8.4 2.5 12 2.5 12s3.5 7 9.5 7c1.4 0 2.7-.3 3.9-.9" />
    </SvgIcon>
  );
}

export function IconInfo(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 11v5M12 7.8h.01" />
    </SvgIcon>
  );
}

export function IconCopy(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <rect x="9" y="9" width="11" height="11" />
      <path d="M5 15H4V4h11v1" />
    </SvgIcon>
  );
}

export function IconHome(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 16} className={props.className}>
      <path d="m3 11 9-8 9 8" />
      <path d="M5 10v10h14V10" />
      <path d="M10 20v-6h4v6" />
    </SvgIcon>
  );
}

export function IconClose(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 18} className={props.className}>
      <path d="M6 6l12 12M18 6 6 18" />
    </SvgIcon>
  );
}

export function IconSpark(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 18} className={props.className}>
      <path d="m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3z" />
    </SvgIcon>
  );
}

export function IconShield(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 18} className={props.className}>
      <path d="M12 3 4 6.5v5.5c0 4.6 3.2 8 8 9 4.8-1 8-4.4 8-9V6.5z" />
      <path d="m9 12 2 2 4-4" />
    </SvgIcon>
  );
}

export function IconFactCheck(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 20} className={props.className}>
      <rect x="4" y="4" width="16" height="16" />
      <path d="M8 9h4M8 13h3M8 17h4" />
      <path d="m14.5 13 1.5 1.5 2.5-3" />
    </SvgIcon>
  );
}

export function IconClock(props: IconProps) {
  return (
    <SvgIcon size={props.size ?? 18} className={props.className}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </SvgIcon>
  );
}

/* Decorative crisp-edge pixel & halftone SVGs matching the reference screenshots */

export function Question3D({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 156 176"
      shapeRendering="crispEdges"
      className={className}
      aria-hidden="true"
    >
      <g transform="rotate(-10 78 88)">
        {/* Black 3D extrusion */}
        <path
          d="M42 22h66l18 18v34l-18 18H84v18H62V82h34V46H58v16H36V40z"
          fill="#101010"
          transform="translate(10 10)"
        />
        <rect x="70" y="130" width="28" height="28" fill="#101010" />
        {/* Front amber-to-coral block with halftone pattern */}
        <path
          d="M36 16h66l18 18v34l-18 18H78v18H56V76h34V40H52v16H30V34z"
          fill="#e9b63b"
          stroke="#101010"
          strokeWidth="5"
        />
        <path d="M56 76h22v28H56z" fill="#d45d47" stroke="#101010" strokeWidth="4" />
        <path d="M90 34h30v34l-18 18H90z" fill="#d45d47" />
        {/* Specular highlight */}
        <rect x="42" y="21" width="46" height="7" fill="#fff3c4" fillOpacity="0.85" />
        {/* Halftone shadow dots */}
        <rect x="94" y="42" width="5" height="5" fill="#101010" />
        <rect x="104" y="42" width="5" height="5" fill="#101010" />
        <rect x="99" y="52" width="5" height="5" fill="#101010" />
        <rect x="109" y="52" width="5" height="5" fill="#101010" />
        <rect x="94" y="62" width="5" height="5" fill="#101010" />
        <rect x="104" y="62" width="5" height="5" fill="#101010" />
        <rect x="61" y="88" width="4" height="4" fill="#101010" />
        <rect x="69" y="88" width="4" height="4" fill="#101010" />
        <rect x="65" y="95" width="4" height="4" fill="#101010" />
        {/* Dot square */}
        <rect x="58" y="120" width="28" height="28" fill="#e9b63b" stroke="#101010" strokeWidth="5" />
        <rect x="63" y="125" width="18" height="6" fill="#fff3c4" fillOpacity="0.8" />
        <rect x="63" y="137" width="18" height="6" fill="#d45d47" />
      </g>
    </svg>
  );
}

export function Shield3D({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 156 172"
      shapeRendering="crispEdges"
      className={className}
      aria-hidden="true"
    >
      <g transform="rotate(6 78 86)">
        {/* Offset shadow */}
        <polygon points="86,20 140,42 132,110 86,156 40,110 32,42" fill="#101010" />
        {/* Outer cyan bevel */}
        <polygon
          points="76,12 130,34 122,102 76,148 30,102 22,34"
          fill="#7cb5c8"
          stroke="#101010"
          strokeWidth="6"
        />
        {/* Inner violet facet */}
        <polygon points="76,26 114,42 108,94 76,130 44,94 38,42" fill="#5a4ae3" />
        {/* Top bevel highlight */}
        <polygon points="76,26 114,42 76,50 38,42" fill="#fff3c4" fillOpacity="0.6" />
        {/* Subtle halftone dots */}
        <rect x="48" y="54" width="4" height="4" fill="#101010" fillOpacity="0.45" />
        <rect x="48" y="64" width="4" height="4" fill="#101010" fillOpacity="0.45" />
        <rect x="102" y="54" width="4" height="4" fill="#101010" fillOpacity="0.45" />
        <rect x="102" y="64" width="4" height="4" fill="#101010" fillOpacity="0.45" />
        {/* Amber padlock */}
        <path
          d="M62 76V62c0-8 6-13 14-13s14 5 14 13v14"
          fill="none"
          stroke="#e9b63b"
          strokeWidth="7"
        />
        <rect x="52" y="74" width="48" height="38" fill="#e9b63b" stroke="#101010" strokeWidth="5" />
        <rect x="72" y="86" width="8" height="14" fill="#101010" />
      </g>
    </svg>
  );
}

export function PixelClusterTopRight({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 80 80" shapeRendering="crispEdges" className={className} aria-hidden="true">
      <rect x="56" y="0" width="14" height="14" fill="#101010" />
      <rect x="42" y="14" width="14" height="14" fill="#101010" />
      <rect x="56" y="28" width="14" height="14" fill="#101010" />
      <rect x="28" y="28" width="14" height="14" fill="#101010" />
      <rect x="14" y="42" width="14" height="14" fill="#101010" />
      <rect x="42" y="42" width="14" height="14" fill="#101010" />
      <rect x="28" y="56" width="14" height="14" fill="#101010" />
    </svg>
  );
}

export function PixelClusterBottomLeft({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 80 80" shapeRendering="crispEdges" className={className} aria-hidden="true">
      <rect x="8" y="8" width="14" height="14" fill="#101010" />
      <rect x="22" y="22" width="14" height="14" fill="#101010" />
      <rect x="8" y="36" width="14" height="14" fill="#101010" />
      <rect x="36" y="36" width="14" height="14" fill="#101010" />
      <rect x="22" y="50" width="14" height="14" fill="#101010" />
    </svg>
  );
}

export function PixelBracket({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 96 144" shapeRendering="crispEdges" className={className} aria-hidden="true">
      <rect x="44" y="0" width="52" height="36" fill="#101010" />
      <rect x="24" y="36" width="52" height="36" fill="#101010" />
      <rect x="8" y="72" width="52" height="36" fill="#101010" />
      <rect x="8" y="108" width="52" height="36" fill="#101010" />
    </svg>
  );
}

export function CoralCluster({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 80 80" shapeRendering="crispEdges" className={className} aria-hidden="true">
      <rect x="14" y="8" width="12" height="12" fill="#d45d47" />
      <rect x="34" y="14" width="12" height="12" fill="#d45d47" />
      <rect x="22" y="28" width="12" height="12" fill="#d45d47" />
      <rect x="52" y="24" width="12" height="12" fill="#d45d47" />
      <rect x="42" y="42" width="12" height="12" fill="#d45d47" />
      <rect x="14" y="52" width="12" height="12" fill="#d45d47" />
    </svg>
  );
}

export function FaqClusterBL({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 80 80" shapeRendering="crispEdges" className={className} aria-hidden="true">
      <rect x="6" y="10" width="10" height="10" fill="#d45d47" />
      <rect x="22" y="18" width="10" height="10" fill="#7cb5c8" />
      <rect x="8" y="34" width="10" height="10" fill="#5a4ae3" />
      <rect x="26" y="38" width="10" height="10" fill="#e9b63b" />
      <rect x="14" y="54" width="10" height="10" fill="#d45d47" />
      <rect x="42" y="50" width="10" height="10" fill="#e9b63b" />
    </svg>
  );
}
