import Link from "next/link";

import { LandingFooter } from "@/components/landing/LandingFooter";
import { LandingNavbar } from "@/components/landing/LandingNavbar";

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-[#F7F4FF] text-[#160F2E] flex flex-col">
      <LandingNavbar />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12 sm:px-6">
        <div className="rounded-3xl border border-[#EAE5FB] bg-white p-6 shadow-xs sm:p-8 space-y-4">
          <h1 className="font-sans text-2xl font-bold text-[#17112E]">Privacy Policy</h1>
          <p className="text-sm leading-relaxed text-[#524973]">
            CreatorMitra uses HttpOnly session cookies for platform authentication and stores
            only the account data, public Instagram snapshots, content plans, and AI
            generations explicitly initiated by the authenticated user.
          </p>
          <p className="text-sm leading-relaxed text-[#524973]">
            Public Instagram profile imports collect publicly available metadata only and do not
            access private Instagram Insights or private audience demographics. You can
            disconnect saved public profiles at any time inside Instagram Connect.
          </p>
          <div className="pt-2">
            <Link href="/" className="text-sm font-semibold text-[#7C3AED] hover:underline">
              ← Back to Home
            </Link>
          </div>
        </div>
      </main>
      <LandingFooter />
    </div>
  );
}
