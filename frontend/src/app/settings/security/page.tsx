"use client";

import { useState, type FormEvent } from "react";

import { AppShell } from "@/components/auth/AppShell";
import { useAuth } from "@/components/auth/AuthProvider";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import {
  Badge,
  Button,
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
  StatusAlert,
  TextField,
} from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";

export default function SecuritySettingsPage() {
  return (
    <ProtectedRoute>
      <SecuritySettingsContent />
    </ProtectedRoute>
  );
}

function SecuritySettingsContent() {
  const { user, logout, logoutAll, restoreSession } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [idToken, setIdToken] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [linkMessage, setLinkMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!user) {
    return null;
  }

  const handleLinkGoogle = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);
    setLinkMessage(null);

    if (!currentPassword || !idToken.trim()) {
      setErrorMessage("Both your current password and a verified Google ID token are required.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.linkGoogle({
        current_password: currentPassword,
        id_token: idToken.trim(),
      });
      setLinkMessage(res.message);
      setCurrentPassword("");
      setIdToken("");
      await restoreSession();
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError ? err.message : "Could not link Google account."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <section className="space-y-1">
        <h1 className="font-sans text-xl font-bold tracking-tight text-ink-primary sm:text-2xl">
          Account Security &amp; Identity Linking
        </h1>
        <p className="text-sm text-ink-secondary">
          Manage your active sessions and explicitly link Google sign-in with password
          re-authentication.
        </p>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Explicit Google Account Linking (SEC-02)</CardTitle>
              <CardDescription>
                CreatorMitra never merges Google logins silently. Confirm your password first.
              </CardDescription>
            </div>
            <Badge tone="info">CSRF + Re-Auth</Badge>
          </CardHeader>

          <div className="space-y-4">
            {errorMessage ? (
              <StatusAlert tone="error" title="Linking rejected" description={errorMessage} />
            ) : null}
            {linkMessage ? (
              <StatusAlert tone="success" title="Google linked" description={linkMessage} />
            ) : null}

            <form onSubmit={(e) => void handleLinkGoogle(e)} className="space-y-3.5" noValidate>
              <TextField
                label="Current CreatorMitra password"
                name="current_password"
                type="password"
                required
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Confirm your current password"
              />
              <TextField
                label="Verified Google OIDC ID token"
                name="id_token"
                type="text"
                required
                hint="Google email must match your verified CreatorMitra email address."
                value={idToken}
                onChange={(e) => setIdToken(e.target.value)}
                placeholder="Paste verified Google ID token"
              />
              <Button type="submit" variant="primary" size="md" disabled={submitting}>
                {submitting ? "Linking account..." : "Confirm & Link Google Account"}
              </Button>
            </form>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Session Management</CardTitle>
              <CardDescription>
                Signed in as {user.email} ({user.role})
              </CardDescription>
            </div>
            <Badge tone="success">Active</Badge>
          </CardHeader>

          <div className="space-y-3 text-sm text-ink-secondary">
            <p>
              Signing out revokes your HttpOnly refresh session on the backend without touching
              connected Instagram tokens.
            </p>
            <div className="flex flex-wrap gap-2.5 pt-1">
              <Button variant="outline" size="md" onClick={() => void logout()}>
                Sign Out Current Session
              </Button>
              <Button
                variant="secondary"
                size="md"
                className="border-rose-200 bg-rose-50 text-rose-800 hover:bg-rose-100"
                onClick={() => void logoutAll()}
              >
                Revoke All Active Sessions
              </Button>
            </div>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
