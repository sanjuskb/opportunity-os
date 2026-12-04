'use client';

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import type { Session, User } from '@supabase/supabase-js';
import { OpportunityApiClient } from '@opportunity-os/api-client';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import { extractOAuthProfileFields } from '@/lib/auth/oauth';
import { resolvePostAuthRoute } from '@/lib/auth/redirect';
import { resetPostHogUser, trackEvent } from '@/lib/observability/posthog';

interface AuthContextValue {
  user: User | null;
  session: Session | null;
  loading: boolean;
  isConfigured: boolean;
  apiClient: OpportunityApiClient;
  refreshSession: () => Promise<Session | null>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || '/api/v1';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const isConfigured = Boolean(getSupabasePublicConfig());
  const [session, setSession] = useState<Session | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(isConfigured);

  const apiClient = useMemo(() => new OpportunityApiClient(API_BASE_URL), []);

  useEffect(() => {
    if (!isConfigured) {
      setLoading(false);
      return;
    }

    const supabase = createClient();
    let mounted = true;

    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      const activeSession = data.session ?? null;
      setSession(activeSession);
      setUser(activeSession?.user ?? null);
      apiClient.setToken(activeSession?.access_token ?? '');
      setLoading(false);
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!mounted) return;
      setSession(nextSession);
      setUser(nextSession?.user ?? null);
      apiClient.setToken(nextSession?.access_token ?? '');
      setLoading(false);
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, [apiClient, isConfigured]);

  // Recover Supabase email verification links that landed on `/` (Site URL fallback)
  // and route authenticated sessions straight into the workspace instead of leaving users on landing.
  useEffect(() => {
    if (typeof window === 'undefined' || !isConfigured) return;
    const { pathname, search, hash } = window.location;
    if (pathname !== '/') return;

    const params = new URLSearchParams(search);
    const code = params.get('code');
    const tokenHash = params.get('token_hash');
    const typeParam = params.get('type');
    if (code || tokenHash) {
      const nextParam =
        params.get('next') ||
        (typeParam === 'signup'
          ? '/onboarding'
          : typeParam === 'recovery'
          ? '/reset-password'
          : '/overview');
      const callbackParams = new URLSearchParams();
      if (code) callbackParams.set('code', code);
      if (tokenHash) callbackParams.set('token_hash', tokenHash);
      if (typeParam) callbackParams.set('type', typeParam);
      callbackParams.set('next', nextParam);
      window.location.replace(`/auth/callback?${callbackParams.toString()}`);
      return;
    }

    if (hash && (hash.includes('type=recovery') || (hash.includes('error_code=otp_expired') && hash.includes('recovery')))) {
      router.replace(`/reset-password${hash}`);
      return;
    }

    if (hash && (hash.includes('access_token=') || hash.includes('type=signup') || hash.includes('type=magiclink'))) {
      const supabase = createClient();
      void supabase.auth.getSession().then(async ({ data }) => {
        if (data.session) {
          apiClient.setToken(data.session.access_token);
          const requestedRole =
            typeof data.session.user.user_metadata?.requested_role === 'string'
              ? data.session.user.user_metadata.requested_role
              : null;
          try {
            const prof = await apiClient.getMyProfile();
            router.replace(
              resolvePostAuthRoute({
                userRole: prof.userRole,
                onboardingCompleted: prof.onboardingCompleted,
                requestedRole,
              })
            );
          } catch {
            router.replace(hash.includes('type=signup') ? '/onboarding' : '/overview');
          }
        }
      });
    }
  }, [apiClient, isConfigured, router]);

  // Auto-provision user profile in backend Postgres on first authenticated sign-in
  // (bridges hosted Supabase Auth users cleanly into local PG17 development DB).
  useEffect(() => {
    if (!session?.access_token || !user?.id) return;
    let cancelled = false;
    apiClient.setToken(session.access_token);
    void apiClient.getMyProfile().catch(async () => {
      if (cancelled) return;
      const meta = (user.user_metadata ?? {}) as Record<string, unknown>;
      const rawLang = typeof meta.preferred_language === 'string' ? meta.preferred_language : undefined;
      const { fullName: rawName, avatarUrl: rawAvatar } = extractOAuthProfileFields(meta);
      try {
        await apiClient.updateMyProfile({
          ...(rawName ? { fullName: rawName } : {}),
          ...(rawAvatar ? { avatarUrl: rawAvatar } : {}),
          ...(rawLang ? { preferredLanguage: rawLang } : {}),
        });
      } catch {
        // Ignore transient network errors while backend boots
      }
    });
    return () => {
      cancelled = true;
    };
  }, [apiClient, session?.access_token, user?.id, user?.user_metadata]);

  const refreshSession = useCallback(async (): Promise<Session | null> => {
    if (!isConfigured) return null;
    const supabase = createClient();
    const { data, error } = await supabase.auth.refreshSession();
    if (error) {
      apiClient.setToken('');
      setSession(null);
      setUser(null);
      return null;
    }
    const nextSession = data.session ?? null;
    setSession(nextSession);
    setUser(nextSession?.user ?? null);
    apiClient.setToken(nextSession?.access_token ?? '');
    return nextSession;
  }, [apiClient, isConfigured]);

  useEffect(() => {
    apiClient.setUnauthorizedHandler(async () => {
      const nextSession = await refreshSession();
      return nextSession?.access_token ?? null;
    });
    return () => {
      apiClient.setUnauthorizedHandler(undefined);
    };
  }, [apiClient, refreshSession]);

  const signOut = useCallback(async () => {
    trackEvent('user_logged_out');
    resetPostHogUser();
    if (isConfigured) {
      const supabase = createClient();
      await supabase.auth.signOut();
    }
    apiClient.setToken('');
    setSession(null);
    setUser(null);
    router.push('/login');
    router.refresh();
  }, [apiClient, isConfigured, router]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      session,
      loading,
      isConfigured,
      apiClient,
      refreshSession,
      signOut,
    }),
    [apiClient, isConfigured, loading, refreshSession, session, signOut, user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider.');
  }
  return ctx;
}
