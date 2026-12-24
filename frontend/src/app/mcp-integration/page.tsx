"use client";

import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Play,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { DashboardLayout } from "@/components/dashboard";
import { Button, StatusAlert } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatRelativeSyncTime } from "@/lib/dashboard-helpers";
import {
  modulesApi,
  type MCPStatusResponse,
  type MCPTestConnectionResponse,
  type MCPToolItem,
} from "@/lib/modules-api";

export default function MCPIntegrationPage() {
  return (
    <ProtectedRoute allowedRoles={["creator", "admin"]}>
      <MCPIntegrationWorkspace />
    </ProtectedRoute>
  );
}

function MCPIntegrationWorkspace() {
  const [searchQuery, setSearchQuery] = useState("");
  const [statusData, setStatusData] = useState<MCPStatusResponse | null>(null);
  const [tools, setTools] = useState<MCPToolItem[]>([]);
  const [expandedTool, setExpandedTool] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<MCPTestConnectionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadMcp = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [statusRes, toolsRes] = await Promise.allSettled([
      modulesApi.getMcpStatus(),
      modulesApi.listMcpTools(),
    ]);

    if (statusRes.status === "fulfilled") {
      setStatusData(statusRes.value);
    } else {
      setError(
        statusRes.reason instanceof ApiClientError
          ? statusRes.reason.message
          : "Failed to check MCP server status."
      );
    }

    if (toolsRes.status === "fulfilled") {
      setTools(toolsRes.value.items);
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    void loadMcp();
  }, [loadMcp]);

  const handleTestConnection = async () => {
    setTesting(true);
    setError(null);
    try {
      const res = await modulesApi.testMcpConnection();
      setTestResult(res);
      await loadMcp();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "MCP connection test failed."
      );
    } finally {
      setTesting(false);
    }
  };

  const filteredTools = tools.filter((tool) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.trim().toLowerCase();
    return (
      tool.name.toLowerCase().includes(q) ||
      tool.description.toLowerCase().includes(q)
    );
  });

  return (
    <DashboardLayout
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      notifications={[]}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-[#EFEBFB] text-[#7C3AED]">
              <Cpu className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-sans text-2xl font-bold tracking-tight text-[#17112E]">
                  MCP Integration
                </h1>
                <span className="rounded-full bg-[#EFEBFB] px-2.5 py-0.5 text-[11px] font-semibold text-[#5B21B6]">
                  Streamable HTTP
                </span>
              </div>
              <p className="mt-0.5 text-sm text-[#5F577C]">
                Monitor CreatorMitra&apos;s Model Context Protocol server health, registered tools,
                and authenticated connection checks.
              </p>
            </div>
          </div>

          <Button
            variant="primary"
            size="sm"
            disabled={testing}
            onClick={() => void handleTestConnection()}
            className="h-10 rounded-xl bg-gradient-to-r from-[#8B5CF6] via-[#A855F7] to-[#EC4899] px-4 text-xs font-semibold"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {testing ? "Testing..." : "Test Connection"}
          </Button>
        </div>

        {error ? <StatusAlert tone="error" title="MCP Error" description={error} /> : null}

        {testResult ? (
          <StatusAlert
            tone={testResult.success ? "success" : "warning"}
            title={
              testResult.success
                ? `Connection Healthy (${testResult.latency_ms} ms)`
                : "Connection Degraded"
            }
            description={`${testResult.message} Checks: database=${testResult.checks.database}, redis=${testResult.checks.redis}, registry=${testResult.checks.tool_registry}.`}
          />
        ) : null}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-sans text-base font-bold text-[#17112E]">
                MCP Server Status
              </h2>
              {statusData ? (
                <span
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold",
                    statusData.status === "healthy"
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-amber-50 text-amber-800"
                  )}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  {statusData.status === "healthy" ? "Healthy" : "Degraded"}
                </span>
              ) : null}
            </div>

            {loading ? (
              <div className="mt-4 h-24 animate-pulse rounded-xl bg-[#FAF8FF]" />
            ) : statusData ? (
              <dl className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div className="rounded-xl bg-[#FAF8FF] p-3">
                  <dt className="text-[#6B6488]">Server</dt>
                  <dd className="mt-1 font-bold text-[#17112E]">{statusData.server_name}</dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] p-3">
                  <dt className="text-[#6B6488]">Protocol</dt>
                  <dd className="mt-1 font-bold text-[#17112E]">{statusData.protocol_version}</dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] p-3">
                  <dt className="text-[#6B6488]">Database / Redis</dt>
                  <dd className="mt-1 font-bold text-[#17112E]">
                    {statusData.database_status} / {statusData.redis_status}
                  </dd>
                </div>
                <div className="rounded-xl bg-[#FAF8FF] p-3">
                  <dt className="text-[#6B6488]">Last Checked</dt>
                  <dd className="mt-1 font-bold text-[#17112E]">
                    {formatRelativeSyncTime(statusData.last_checked_at)}
                  </dd>
                </div>
              </dl>
            ) : null}
          </section>

          <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-6">
            <h2 className="font-sans text-base font-bold text-[#17112E]">MCP Overview</h2>
            <p className="mt-0.5 text-xs text-[#645B84]">
              Only implemented, registered tools and live dependency states are reported.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
              <div className="rounded-xl bg-[#FAF8FF] p-3">
                <p className="text-[#6B6488]">Registered Tools</p>
                <p className="mt-1 font-sans text-lg font-bold text-[#17112E] tabular-nums">
                  {statusData?.registered_tools_count ?? tools.length}
                </p>
              </div>
              <div className="rounded-xl bg-[#FAF8FF] p-3">
                <p className="text-[#6B6488]">Transport</p>
                <p className="mt-1 font-semibold text-[#17112E]">Streamable HTTP</p>
              </div>
              <div className="rounded-xl bg-[#FAF8FF] p-3">
                <p className="text-[#6B6488]">Endpoint</p>
                <p className="mt-1 font-mono text-[11px] font-semibold text-[#5B21B6]">
                  {statusData?.endpoint_url ?? "/api/v1/mcp"}
                </p>
              </div>
            </div>
          </section>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)] lg:col-span-8">
            <h2 className="font-sans text-base font-bold text-[#17112E]">
              Available Tools ({filteredTools.length})
            </h2>
            <p className="text-xs text-[#645B84]">
              Click any tool to inspect its JSON input schema
            </p>

            <div className="mt-4 space-y-2.5">
              {filteredTools.map((tool) => {
                const isExpanded = expandedTool === tool.name;
                return (
                  <div
                    key={tool.name}
                    className="rounded-xl border border-[#EFEBFB] bg-[#FCFBFF]"
                  >
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedTool((prev) => (prev === tool.name ? null : tool.name))
                      }
                      className="flex w-full items-center justify-between gap-3 p-3.5 text-left"
                    >
                      <div className="min-w-0">
                        <p className="font-mono text-xs font-bold text-[#5B21B6]">{tool.name}</p>
                        <p className="mt-0.5 text-xs text-[#5F577C]">{tool.description}</p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold capitalize text-emerald-700">
                          {tool.availability}
                        </span>
                        {isExpanded ? (
                          <ChevronUp className="h-4 w-4 text-[#7E7699]" aria-hidden="true" />
                        ) : (
                          <ChevronDown className="h-4 w-4 text-[#7E7699]" aria-hidden="true" />
                        )}
                      </div>
                    </button>
                    {isExpanded ? (
                      <div className="border-t border-[#EFEBFB] bg-[#160B2E] p-3.5 text-[11px] text-purple-100">
                        <pre className="overflow-x-auto font-mono">
                          {JSON.stringify(tool.input_schema, null, 2)}
                        </pre>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </section>

          <div className="space-y-5 lg:col-span-4">
            <section className="rounded-2xl border border-[#EAE5FB] bg-white p-5 shadow-[0_6px_22px_rgba(31,18,68,0.04)]">
              <h2 className="flex items-center gap-2 font-sans text-base font-bold text-[#17112E]">
                <Terminal className="h-4 w-4 text-[#7C3AED]" aria-hidden="true" />
                Configuration Instructions
              </h2>
              <ol className="mt-3 space-y-2.5 text-xs text-[#4F476E]">
                <li className="rounded-xl bg-[#FAF8FF] p-3">
                  <strong>1. Open MCP Client:</strong> Launch Claude Desktop, Cursor, or VS Code
                  with MCP support.
                </li>
                <li className="rounded-xl bg-[#FAF8FF] p-3">
                  <strong>2. Configure Server:</strong> Point your client to the authenticated
                  CreatorMitra Streamable HTTP endpoint (<code>/api/v1/mcp</code>).
                </li>
                <li className="rounded-xl bg-[#FAF8FF] p-3">
                  <strong>3. Verify Readiness:</strong> Use the &ldquo;Test Connection&rdquo; button
                  above to confirm DB, Redis, and tool registry health.
                </li>
              </ol>
            </section>

            <section className="rounded-2xl border border-[#E3DAFA] bg-gradient-to-br from-[#FAF7FF] to-white p-5">
              <div className="flex items-center gap-2 text-[#4C1D95]">
                <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
                <h2 className="font-sans text-sm font-bold">Security &amp; Privacy Notice</h2>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-[#5F577C]">
                API keys, session secrets, and OAuth tokens are never exposed in the UI, logs, or
                MCP tool responses. All tool access is scoped to the authenticated CreatorMitra
                account.
              </p>
            </section>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
