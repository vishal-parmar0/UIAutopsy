import type { Metadata } from "next";
import { Kanit, Spline_Sans_Mono } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const displayFont = Kanit({
  subsets: ["latin"],
  weight: ["800"],
  style: ["normal", "italic"],
  variable: "--font-display",
  display: "swap",
});

const bodyFont = Spline_Sans_Mono({
  subsets: ["latin"],
  weight: ["400", "700"],
  style: ["normal"],
  variable: "--font-body",
  display: "swap",
});

export const metadata: Metadata = {
  title: "UIAutopsy — Live Button Diagnostics Powered by Gemma 4",
  description:
    "Audit whether interactive UI controls on a live website actually work using real headless Chromium and Google Gemma 4.",
};

const THEME_INIT_SCRIPT = `(function(){try{var k="uiautopsy_theme_v1";var t=window.localStorage.getItem(k);document.documentElement.setAttribute("data-theme",t==="light"?"light":"dark");}catch(e){document.documentElement.setAttribute("data-theme","dark");}})();`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html
      lang="en"
      data-theme="dark"
      suppressHydrationWarning
      className={`${displayFont.variable} ${bodyFont.variable}`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
