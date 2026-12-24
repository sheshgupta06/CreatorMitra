"use client";

import { AppShell } from "@/components/auth/AppShell";
import { useAuth } from "@/components/auth/AuthProvider";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { Badge, Card, CardDescription, CardHeader, CardTitle, EmptyState } from "@/components/ui";

export default function AdminPage() {
  return (
    <ProtectedRoute allowedRoles={["admin"]}>
      <AdminWorkspace />
    </ProtectedRoute>
  );
}

function AdminWorkspace() {
  const { user } = useAuth();

  if (!user) {
    return null;
  }

  return (
    <AppShell>
      <section className="rounded-2xl border border-borderSubtle bg-canvas p-5 shadow-card sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Badge tone="info">Module 12 — Admin &amp; Data Management</Badge>
              <Badge tone="success">Single Super Admin Policy</Badge>
            </div>
            <h1 className="font-sans text-xl font-bold tracking-tight text-ink-primary sm:text-2xl">
              Platform Governance Console
            </h1>
            <p className="text-sm text-ink-secondary">
              Restricted to verified Super Admin identity (`{user.email}`). Creator and Brand roles
              are blocked server-side and client-side from accessing admin operations.
            </p>
          </div>
        </div>
      </section>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Admin Operations Foundation</CardTitle>
            <CardDescription>
              User management, verified data sources, background job logs, and audit trails
            </CardDescription>
          </div>
          <Badge tone="neutral">RBAC Enforced</Badge>
        </CardHeader>
        <EmptyState
          title="Admin data tables unlock in upcoming phases"
          description="Admin role verification (`get_active_principal_and_db` + `require_role('admin')`) and single-admin DB constraint (`uq_user_roles_single_admin`) are active. Operational admin CRUD panels connect once analytics & job management APIs ship."
        />
      </Card>
    </AppShell>
  );
}
