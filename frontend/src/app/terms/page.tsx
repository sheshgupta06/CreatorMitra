import Link from "next/link";

import { LandingFooter } from "@/components/landing/LandingFooter";
import { LandingNavbar } from "@/components/landing/LandingNavbar";

export default function TermsPage() {
  return (
    <div className="min-h-screen bg-[#F7F4FF] text-[#160F2E] flex flex-col">
      <LandingNavbar />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12 sm:px-6">
        <div className="rounded-3xl border border-[#EAE5FB] bg-white p-6 shadow-xs sm:p-8 space-y-4">
          <h1 className="font-sans text-2xl font-bold text-[#17112E]">Terms of Service</h1>
          <p className="text-sm leading-relaxed text-[#524973]">
            CreatorMitra provides AI-assisted creator intelligence, content planning, and
            script-generation tools. AI recommendations are advisory and do not guarantee
            specific follower counts, reach, or engagement outcomes.
          </p>
          <p className="text-sm leading-relaxed text-[#524973]">
            Users are responsible for ensuring that imported public usernames and planned
            content comply with applicable platform rules and laws.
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
