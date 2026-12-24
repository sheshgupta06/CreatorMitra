"use client";

import { useState } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout } from "@/components/dashboard";
import { ReelStudioLayout } from "@/components/reel-studio/ReelStudioLayout";

export default function AIReelStudioPage() {
  const [searchQuery, setSearchQuery] = useState("");

  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <DashboardLayout
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        notifications={[]}
      >
        <ReelStudioLayout />
      </DashboardLayout>
    </ProtectedRoute>
  );
}
