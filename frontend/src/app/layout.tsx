import type { Metadata } from "next";
import { Geist, Inter } from "next/font/google";
import type { ReactNode } from "react";

import { AuthProvider } from "@/components/auth/AuthProvider";
import { InstagramProfileProvider } from "@/components/dashboard/InstagramProfileProvider";

import "./globals.css";

const geist = Geist({
  subsets: ["latin"],
  variable: "--font-geist",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "CreatorMitra — Your Creator Growth Partner",
  description:
    "AI-Powered Creator Intelligence & Growth Platform built with light-first analytics clarity.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={`${geist.variable} ${inter.variable}`}>
      <body className="min-h-screen bg-canvas text-ink-primary antialiased">
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <AuthProvider>
          <InstagramProfileProvider>{children}</InstagramProfileProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
