"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { Button, Card, ErrorState, LoadingState } from "@/components/ui";
import { canUserAccessRoute, sanitizeNextPath } from "@/lib/auth-navigation";
import type { UserRole } from "@/lib/auth-types";

export function ProtectedRoute({
  allowedRoles,
  children,
}: {
  allowedRoles?: readonly UserRole[];
  children: ReactNode;
}) {
  const { status, user, explicitSignedOut, restoreSession } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  const access = canUserAccessRoute(user, allowedRoles);

  useEffect(() => {
    if (status === "unauthenticated") {
      if (explicitSignedOut) {
        router.replace("/login");
      } else {
        const nextTarget = sanitizeNextPath(pathname);
        router.replace(`/login?next=${encodeURIComponent(nextTarget)}`);
      }
    }
  }, [status, explicitSignedOut, pathname, router]);

  if (status === "loading") {
    return (
      <div className="mx-auto flex min-h-screen max-w-3xl items-center justify-center p-6">
        <div className="w-full max-w-md">
          <LoadingState label="Verifying your CreatorMitra session..." />
        </div>
      </div>
    );
  }

  if (status === "unauthenticated" || access.reason === "unauthenticated") {
    return (
      <div className="mx-auto flex min-h-screen max-w-md items-center justify-center p-6">
        <Card className="w-full space-y-3 text-center">
          <p className="font-sans text-base font-semibold text-ink-primary">
            Authentication required
          </p>
          <p className="text-sm text-ink-secondary">
            Redirecting to CreatorMitra sign-in...
          </p>
          <Link href={`/login?next=${encodeURIComponent(sanitizeNextPath(pathname))}`}>
            <Button variant="primary" size="md" className="w-full">
              Continue to Sign In
            </Button>
          </Link>
        </Card>
      </div>
    );
  }

  if (access.reason === "unverified") {
    return (
      <div className="mx-auto flex min-h-screen max-w-md items-center justify-center p-6">
        <Card className="w-full space-y-4">
          <ErrorState
            title="Email verification required"
            description="Your CreatorMitra account must be verified before accessing protected workspace features."
          />
          <div className="flex flex-wrap gap-2">
            <Link href="/verify-email">
              <Button variant="primary" size="sm">
                Verify Email
              </Button>
            </Link>
            <Button variant="outline" size="sm" onClick={() => void restoreSession()}>
              Refresh Status
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  if (!access.allowed) {
    return (
      <div className="mx-auto flex min-h-screen max-w-lg items-center justify-center p-6">
        <Card className="w-full space-y-4">
          <ErrorState
            title="Access restricted"
            description="Your account role does not have permission to open this workspace route."
          />
          <Link href="/dashboard">
            <Button variant="primary" size="sm">
              Return to Dashboard
            </Button>
          </Link>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
}
