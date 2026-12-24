import { LandingFooter } from "@/components/landing/LandingFooter";
import { LandingHeroPreview } from "@/components/landing/LandingHeroPreview";
import { LandingNavbar } from "@/components/landing/LandingNavbar";
import { LandingSections } from "@/components/landing/LandingSections";

export default function HomePage() {
  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#F7F4FF] text-[#160F2E]">
      {/* Soft lavender-purple ambient background */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
      >
        <div
          className="absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full opacity-55 blur-3xl"
          style={{
            background:
              "radial-gradient(circle, rgba(168,85,247,0.28) 0%, rgba(168,85,247,0) 70%)",
          }}
        />
        <div
          className="absolute -right-40 top-20 h-[560px] w-[560px] rounded-full opacity-50 blur-3xl"
          style={{
            background:
              "radial-gradient(circle, rgba(236,72,153,0.22) 0%, rgba(236,72,153,0) 70%)",
          }}
        />
      </div>

      <LandingNavbar />

      <main id="main-content">
        <LandingHeroPreview />
        <LandingSections />
      </main>

      <LandingFooter />
    </div>
  );
}
