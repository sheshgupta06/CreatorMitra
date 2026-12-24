"use client";

import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  ErrorState,
  LoadingState,
} from "@/components/ui";
import { apiClient, type HealthResponse } from "@/lib/api-client";

export function HealthStatusCard() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getHealth();
      setHealth(data);
    } catch (err) {
      setHealth(null);
      setError(
        err instanceof Error
          ? err.message
          : "Backend API is not reachable on the configured endpoint."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>Backend API Connectivity</CardTitle>
          <CardDescription>Live probe via centralized API client (`/api/v1/health`)</CardDescription>
        </div>
        <Button variant="outline" size="sm" onClick={() => void checkHealth()}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Check
        </Button>
      </CardHeader>

      {loading ? <LoadingState label="Checking backend health..." /> : null}

      {!loading && error ? (
        <ErrorState
          title="Backend unreachable"
          description={`${error} Start the FastAPI server or Docker stack to verify live connectivity.`}
          onRetry={() => void checkHealth()}
        />
      ) : null}

      {!loading && health ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-borderSubtle bg-surface p-4">
          <div className="space-y-0.5">
            <p className="text-sm font-medium text-ink-primary">{health.service}</p>
            <p className="text-xs text-ink-muted">Environment: {health.environment}</p>
          </div>
          <Badge tone="success">Status: {health.status.toUpperCase()}</Badge>
        </div>
      ) : null}
    </Card>
  );
}
