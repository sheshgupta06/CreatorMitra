import Link from "next/link";

import { BrandLogo } from "@/components/ui";

export function LandingFooter() {
  return (
    <footer className="border-t border-[#EAE3FA] bg-white">
      <div className="mx-auto grid max-w-[1280px] grid-cols-1 gap-8 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-12 lg:px-8">
        <div className="space-y-3 lg:col-span-4">
          <Link href="/" aria-label="CreatorMitra Home">
            <BrandLogo />
          </Link>
          <p className="max-w-xs text-xs leading-relaxed text-[#5F577C]">
            AI-Powered Instagram Creator Growth Platform. Analyze public profiles, plan
            content, and generate Reels with transparent data provenance.
          </p>
        </div>

        <div className="space-y-2.5 lg:col-span-2">
          <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#17112E]">
            Product
          </p>
          <ul className="space-y-2 text-xs text-[#5F577C]">
            <li>
              <Link href="/" className="hover:text-[#6D28D9]">
                Home
              </Link>
            </li>
            <li>
              <Link href="/#what-is-creatormitra" className="hover:text-[#6D28D9]">
                Overview
              </Link>
            </li>
            <li>
              <Link href="/#how-it-works" className="hover:text-[#6D28D9]">
                How It Works
              </Link>
            </li>
            <li>
              <Link href="/#pricing" className="hover:text-[#6D28D9]">
                Pricing
              </Link>
            </li>
          </ul>
        </div>

        <div className="space-y-2.5 lg:col-span-3">
          <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#17112E]">
            Features
          </p>
          <ul className="space-y-2 text-xs text-[#5F577C]">
            <li>
              <Link href="/instagram-connect" className="hover:text-[#6D28D9]">
                Instagram Connect
              </Link>
            </li>
            <li>
              <Link href="/profile-intelligence" className="hover:text-[#6D28D9]">
                Profile Intelligence
              </Link>
            </li>
            <li>
              <Link href="/ai-growth-strategy" className="hover:text-[#6D28D9]">
                AI Growth Strategy
              </Link>
            </li>
            <li>
              <Link href="/ai-reel-studio" className="hover:text-[#6D28D9]">
                AI Reel Studio
              </Link>
            </li>
            <li>
              <Link href="/content-calendar" className="hover:text-[#6D28D9]">
                Content Calendar
              </Link>
            </li>
          </ul>
        </div>

        <div className="space-y-2.5 lg:col-span-3">
          <p className="font-sans text-xs font-bold uppercase tracking-wider text-[#17112E]">
            Resources &amp; Legal
          </p>
          <ul className="space-y-2 text-xs text-[#5F577C]">
            <li>
              <Link href="/#faq" className="hover:text-[#6D28D9]">
                FAQ
              </Link>
            </li>
            <li>
              <Link href="/mcp-integration" className="hover:text-[#6D28D9]">
                MCP Integration
              </Link>
            </li>
            <li>
              <Link href="/privacy" className="hover:text-[#6D28D9]">
                Privacy Policy
              </Link>
            </li>
            <li>
              <Link href="/terms" className="hover:text-[#6D28D9]">
                Terms of Service
              </Link>
            </li>
            <li>
              <a href="mailto:support@creatormitra.com" className="hover:text-[#6D28D9]">
                Contact: support@creatormitra.com
              </a>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-[#F2EEFC] bg-[#FAF8FF] px-4 py-4 text-center text-xs text-[#6B6488]">
        © {new Date().getFullYear()} CreatorMitra. All rights reserved.
      </div>
    </footer>
  );
}
