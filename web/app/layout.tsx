import type { Metadata } from "next";
import { Public_Sans } from "next/font/google";
import type { ReactNode } from "react";
import { Shell } from "@/components/shell";
import "./globals.css";

// Public Sans is the U.S. government's own open typeface.
const font = Public_Sans({ subsets: ["latin"], variable: "--font-public" });
export const metadata: Metadata = {
  title: { default: "CapitolPulse", template: "%s | CapitolPulse" },
  description: "What members of Congress bought and sold, when the public found out, and what happened next.",
  robots: { index: false },
};
export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en" className={font.variable}><body className="font-sans antialiased"><Shell>{children}</Shell></body></html>;
}
