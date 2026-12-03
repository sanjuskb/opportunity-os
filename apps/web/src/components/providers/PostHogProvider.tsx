'use client';

import React, { Suspense, useEffect, useRef } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  capturePageView,
  identifyPostHogUser,
  initPostHog,
  resetPostHogUser,
} from '@/lib/observability/posthog';

function PostHogTracker() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { user, loading } = useAuth();
  const lastTrackedPathRef = useRef<string | null>(null);
  const wasAuthenticatedRef = useRef(false);

  useEffect(() => {
    initPostHog();
  }, []);

  useEffect(() => {
    if (!pathname) return;
    const qs = searchParams?.toString() ?? '';
    const fullUrl = qs
      ? `${window.location.origin}${pathname}?${qs}`
      : `${window.location.origin}${pathname}`;
    if (lastTrackedPathRef.current === fullUrl) {
      return;
    }
    lastTrackedPathRef.current = fullUrl;
    capturePageView(fullUrl);
  }, [pathname, searchParams]);

  useEffect(() => {
    if (loading) return;
    if (user?.id) {
      wasAuthenticatedRef.current = true;
      const meta = (user.user_metadata ?? {}) as Record<string, unknown>;
      const role = typeof meta.user_role === 'string' ? meta.user_role : 'student';
      const preferredLanguage =
        typeof meta.preferred_language === 'string' ? meta.preferred_language : 'en';
      identifyPostHogUser(user.id, { role, preferredLanguage });
    } else if (wasAuthenticatedRef.current) {
      wasAuthenticatedRef.current = false;
      resetPostHogUser();
    }
  }, [user, loading]);

  return null;
}

export function PostHogProvider({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Suspense fallback={null}>
        <PostHogTracker />
      </Suspense>
      {children}
    </>
  );
}
