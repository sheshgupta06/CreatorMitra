"use client";

import { Eye, EyeOff, Lock, Mail, User, UserPlus } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { AuthShell } from "@/components/auth/AuthShell";
import { GoogleOAuthButton } from "@/components/auth/GoogleOAuthButton";
import { Button, StatusAlert, TextField } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";
import type { SignupResponse } from "@/lib/auth-types";

export default function SignupPage() {
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [signupResult, setSignupResult] = useState<SignupResponse | null>(null);
  const [resendFeedback, setResendFeedback] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);

    if (password.length < 10 || password.length > 128) {
      setErrorMessage("Password must be between 10 and 128 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.signup({
        email: email.trim(),
        password,
        display_name: displayName.trim() || null,
      });
      setSignupResult(res);
      setPassword("");
      setConfirmPassword("");
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Unable to complete signup. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    setResending(true);
    setResendFeedback(null);
    setErrorMessage(null);
    try {
      const res = await authApi.resendVerification(email.trim());
      setResendFeedback(
        res.email_delivered_externally
          ? res.message
          : `${res.message} (Server running in local in-memory email capture mode.)`
      );
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Unable to resend verification link.");
      }
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthShell
      title="Create Account"
      subtitle="Join CreatorMitra to analyze your metrics and build your creator workflow with AI."
      footer={
        <span>
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-brand-purple hover:underline">
            Sign In &rarr;
          </Link>
        </span>
      }
    >
      {errorMessage ? (
        <StatusAlert tone="error" title="Registration notice" description={errorMessage} />
      ) : null}

      {signupResult ? (
        <div className="space-y-4">
          <StatusAlert
            tone={
              !signupResult.email_verification_required || signupResult.email_delivered_externally
                ? "success"
                : "warning"
            }
            title={
              !signupResult.email_verification_required
                ? "Account ready"
                : signupResult.email_delivered_externally
                  ? "Verify your email address"
                  : "Account created — verification pending"
            }
            description={
              !signupResult.email_verification_required || signupResult.email_delivered_externally
                ? signupResult.message
                : `${signupResult.message} (Email provider is in local capture mode; no external email was transmitted.)`
            }
          />
          {resendFeedback ? (
            <StatusAlert tone="info" title="Verification update" description={resendFeedback} />
          ) : null}
          <div className="flex flex-col gap-2">
            {signupResult.email_verification_required ? (
              <Button
                variant="outline"
                size="md"
                disabled={resending}
                onClick={() => void handleResend()}
              >
                {resending ? "Sending verification..." : "Resend verification email"}
              </Button>
            ) : null}
            <Link href="/login">
              <Button
                variant="primary"
                size="md"
                className="w-full rounded-xl border-0 bg-gradient-to-r from-[#E1306C] via-[#B83295] to-[#833AB4] text-white"
              >
                Proceed to Sign In
              </Button>
            </Link>
          </div>
        </div>
      ) : (
        <>
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5" noValidate>
            <TextField
              label="Full Name (optional)"
              name="display_name"
              type="text"
              autoComplete="name"
              maxLength={255}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="Aarav Sharma"
              leftIcon={<User className="h-4 w-4" />}
            />

            <TextField
              label="Email"
              name="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Enter your email"
              leftIcon={<Mail className="h-4 w-4" />}
            />

            <TextField
              label="Password"
              name="password"
              type={showPassword ? "text" : "password"}
              required
              autoComplete="new-password"
              hint="Use 10–128 characters. Cannot match your email address."
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a strong password"
              leftIcon={<Lock className="h-4 w-4" />}
              rightAddon={
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="rounded-md p-1.5 text-ink-muted hover:text-ink-primary focus-visible:outline-2"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              }
            />

            <TextField
              label="Confirm Password"
              name="confirm_password"
              type={showConfirmPassword ? "text" : "password"}
              required
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your password"
              leftIcon={<Lock className="h-4 w-4" />}
              rightAddon={
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
                  aria-label={
                    showConfirmPassword ? "Hide confirm password" : "Show confirm password"
                  }
                  className="rounded-md p-1.5 text-ink-muted hover:text-ink-primary focus-visible:outline-2"
                >
                  {showConfirmPassword ? (
                    <EyeOff className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              }
            />

            <Button
              type="submit"
              size="lg"
              disabled={submitting}
              className="mt-1 h-11 w-full rounded-xl border-0 bg-gradient-to-r from-[#E1306C] via-[#B83295] to-[#833AB4] text-sm font-semibold text-white shadow-md transition hover:opacity-95"
            >
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              {submitting ? "Creating account..." : "Create Account"}
            </Button>
          </form>

          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-borderSubtle" />
            <span className="mx-3 shrink-0 text-xs font-medium text-ink-muted">
              or continue with
            </span>
            <div className="flex-grow border-t border-borderSubtle" />
          </div>

          <GoogleOAuthButton label="Continue with Google" />
        </>
      )}
    </AuthShell>
  );
}
