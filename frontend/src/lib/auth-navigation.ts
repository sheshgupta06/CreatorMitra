import type { AuthenticatedUserSummary, UserRole } from "./auth-types";

export interface NavModuleItem {
  id: string;
  moduleNumber: number;
  label: string;
  href: string;
  description: string;
  roles: readonly UserRole[];
  status: "active" | "foundation" | "planned";
}

export const BLUEPRINT_NAV_ITEMS: readonly NavModuleItem[] = [
  {
    id: "dashboard",
    moduleNumber: 1,
    label: "Creator Dashboard",
    href: "/dashboard",
    description: "Central overview of platform status, account summary, and KPIs.",
    roles: ["creator", "brand", "admin"],
    status: "active",
  },
  {
    id: "instagram-connect",
    moduleNumber: 2,
    label: "Instagram Connect",
    href: "/instagram-connect",
    description: "Import public Instagram profile data through CreatorMitra.",
    roles: ["creator", "admin"],
    status: "foundation",
  },
  {
    id: "profile-intelligence",
    moduleNumber: 3,
    label: "Profile Intelligence",
    href: "/dashboard#modules",
    description: "Niche detection, bio positioning, and creator profile scoring.",
    roles: ["creator", "admin"],
    status: "planned",
  },
  {
    id: "content-analyzer",
    moduleNumber: 4,
    label: "Content Analyzer",
    href: "/dashboard#modules",
    description: "Captions, hashtags, topic patterns, hooks, and CTA breakdown.",
    roles: ["creator", "admin"],
    status: "planned",
  },
  {
    id: "performance-analytics",
    moduleNumber: 5,
    label: "Performance Analytics",
    href: "/dashboard#modules",
    description: "Views, reach, engagement rate, save rate, and trends.",
    roles: ["creator", "admin"],
    status: "planned",
  },
  {
    id: "audience-insights",
    moduleNumber: 6,
    label: "Audience Insights",
    href: "/dashboard#modules",
    description: "Demographics and activity timing when Meta permissions allow.",
    roles: ["creator", "admin"],
    status: "planned",
  },
  {
    id: "ai-growth-strategy",
    moduleNumber: 7,
    label: "AI Growth Strategy",
    href: "/growth-strategy",
    description: "Evidence-backed growth recommendations, content ideas, and 7/30-day action plans.",
    roles: ["creator", "admin"],
    status: "active",
  },
  {
    id: "ai-reel-studio",
    moduleNumber: 8,
    label: "AI Reel Studio",
    href: "/reel-studio",
    description: "Personalized Reel ideas, hooks, scripts, scenes, captions, brand voice & library.",
    roles: ["creator", "admin"],
    status: "active",
  },
  {
    id: "content-calendar",
    moduleNumber: 9,
    label: "Content Calendar",
    href: "/dashboard#modules",
    description: "Weekly and monthly content schedule (Phase 11).",
    roles: ["creator", "brand", "admin"],
    status: "planned",
  },
  {
    id: "creator-discovery",
    moduleNumber: 10,
    label: "Creator Discovery",
    href: "/dashboard#modules",
    description: "Niche search and public creator comparison for brands (Phase 11).",
    roles: ["brand", "admin"],
    status: "planned",
  },
  {
    id: "mcp-integration",
    moduleNumber: 11,
    label: "MCP Integration",
    href: "/dashboard#modules",
    description: "Authorized Streamable HTTP MCP tools for AI assistants (Phase 9).",
    roles: ["creator", "admin"],
    status: "planned",
  },
  {
    id: "admin-governance",
    moduleNumber: 12,
    label: "Admin & Data Management",
    href: "/admin",
    description: "Role governance, data sources, import jobs, and system audit.",
    roles: ["admin"],
    status: "active",
  },
];

export function sanitizeNextPath(rawNext: string | null | undefined): string {
  if (!rawNext) {
    return "/dashboard";
  }
  const cleaned = rawNext.trim();
  if (
    !cleaned.startsWith("/") ||
    cleaned.startsWith("//") ||
    cleaned.startsWith("/\\") ||
    cleaned.includes("\\") ||
    cleaned.includes("\r") ||
    cleaned.includes("\n")
  ) {
    return "/dashboard";
  }
  return cleaned;
}

export function getNavigationForRole(role: UserRole): NavModuleItem[] {
  return BLUEPRINT_NAV_ITEMS.filter((item) => item.roles.includes(role));
}

export function canUserAccessRoute(
  user: AuthenticatedUserSummary | null,
  allowedRoles?: readonly UserRole[]
): { allowed: boolean; reason: "unauthenticated" | "unverified" | "forbidden" | null } {
  if (!user) {
    return { allowed: false, reason: "unauthenticated" };
  }
  if (!user.is_email_verified) {
    return { allowed: false, reason: "unverified" };
  }
  if (allowedRoles && allowedRoles.length > 0 && !allowedRoles.includes(user.role)) {
    return { allowed: false, reason: "forbidden" };
  }
  return { allowed: true, reason: null };
}
