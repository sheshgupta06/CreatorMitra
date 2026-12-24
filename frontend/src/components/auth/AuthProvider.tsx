"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { setSessionExpiredHandler } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";
import type {
  AuthenticatedUserSummary,
  InstagramConnectionSummary,
} from "@/lib/auth-types";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthenticatedUserSummary | null;
  instagramConnection: InstagramConnectionSummary | null;
  sessionError: string | null;
  explicitSignedOut: boolean;
  restoreSession: () => Promise<void>;
  setAuthenticatedUser: (user: AuthenticatedUserSummary) => void;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<AuthenticatedUserSummary | null>(null);
  const [instagramConnection, setInstagramConnection] =
    useState<InstagramConnectionSummary | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [explicitSignedOut, setExplicitSignedOut] = useState(false);
  const wasAuthenticatedRef = useRef(false);

  const clearSessionState = useCallback(() => {
    wasAuthenticatedRef.current = false;
    setUser(null);
    setInstagramConnection(null);
    setStatus("unauthenticated");
  }, []);

  const restoreSession = useCallback(async () => {
    if (!wasAuthenticatedRef.current) {
      setStatus("loading");
    }
    setSessionError(null);
    setExplicitSignedOut(false);
    try {
      const me = await authApi.getMe();
      wasAuthenticatedRef.current = true;
      setUser(me.user);
      setInstagramConnection(me.instagram_connection);
      setStatus("authenticated");
    } catch {
      clearSessionState();
    }
  }, [clearSessionState]);

  const setAuthenticatedUser = useCallback((nextUser: AuthenticatedUserSummary) => {
    wasAuthenticatedRef.current = true;
    setExplicitSignedOut(false);
    setUser(nextUser);
    setSessionError(null);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    wasAuthenticatedRef.current = false;
    setExplicitSignedOut(true);
    try {
      await authApi.logout();
    } catch {
      // Clear local memory state even if backend cookie was already invalidated.
    } finally {
      clearSessionState();
    }
  }, [clearSessionState]);

  const logoutAll = useCallback(async () => {
    wasAuthenticatedRef.current = false;
    setExplicitSignedOut(true);
    try {
      await authApi.logoutAll();
    } catch {
      // Clear local memory state even if backend session revocation returns 401.
    } finally {
      clearSessionState();
    }
  }, [clearSessionState]);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      if (wasAuthenticatedRef.current) {
        setSessionError("Your session has expired. Please sign in again.");
      }
      clearSessionState();
    });
    void restoreSession();
    return () => {
      setSessionExpiredHandler(null);
    };
  }, [clearSessionState, restoreSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      instagramConnection,
      sessionError,
      explicitSignedOut,
      restoreSession,
      setAuthenticatedUser,
      logout,
      logoutAll,
    }),
    [
      status,
      user,
      instagramConnection,
      sessionError,
      explicitSignedOut,
      restoreSession,
      setAuthenticatedUser,
      logout,
      logoutAll,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
