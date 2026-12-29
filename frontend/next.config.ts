import type { NextConfig } from "next";

const isProd = process.env.NODE_ENV === "production";
const apiUrlRaw = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

let apiOrigin = "";
try {
  apiOrigin = new URL(apiUrlRaw).origin;
} catch {
  apiOrigin = "";
}

const connectSources = Array.from(
  new Set([
    "'self'",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    ...(apiOrigin ? [apiOrigin] : []),
    "https:",
  ])
).join(" ");

const scriptSrc = isProd
  ? "script-src 'self' 'unsafe-inline'"
  : "script-src 'self' 'unsafe-inline' 'unsafe-eval'";

const csp = [
  "default-src 'self'",
  scriptSrc,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src ${connectSources}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          { key: "Content-Security-Policy", value: csp },
        ],
      },
    ];
  },
};

export default nextConfig;
