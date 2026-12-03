'use client';

import posthog from 'posthog-js';
import { sanitizePostHogProperties, scrubUrlQueryParams } from './sentry-scrub';

export { sanitizePostHogProperties };

export type NexteRaSEventName =
  | 'user_signed_up'
  | 'user_logged_in'
  | 'user_logged_out'
  | 'onboarding_started'
  | 'onboarding_step_completed'
  | 'onboarding_completed'
  | 'opportunity_search_performed'
  | 'opportunity_viewed'
  | 'opportunity_saved'
  | 'resume_generation_started'
  | 'resume_generation_completed'
  | 'resume_exported'
  | 'application_created'
  | 'application_status_changed'
  | 'mock_interview_started'
  | 'mock_interview_completed'
  | 'voice_session_started'
  | 'voice_session_completed'
  | 'agent_workflow_started'
  | 'agent_workflow_completed'
  | 'human_approval_requested'
  | 'human_approval_completed';

const CONSENT_STORAGE_KEY = 'nexteras_analytics_consent';

let initialized = false;
let lastIdentifiedUserId: string | null = null;
let lastIdentifiedMetaKey: string | null = null;

function isConfigured(): boolean {
  return Boolean(process.env.NEXT_PUBLIC_POSTHOG_KEY?.trim());
}

export function getAnalyticsEnvironment(): string {
  return (
    process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT?.trim() ||
    process.env.NODE_ENV ||
    'development'
  );
}

export function hasAnalyticsConsent(): boolean {
  if (typeof window === 'undefined') return true;
  try {
    return window.localStorage.getItem(CONSENT_STORAGE_KEY) !== 'denied';
  } catch {
    return true;
  }
}

export function initPostHog(): boolean {
  if (typeof window === 'undefined' || !isConfigured()) {
    return false;
  }
  if (initialized) {
    return true;
  }

  const key = process.env.NEXT_PUBLIC_POSTHOG_KEY!.trim();
  const host = process.env.NEXT_PUBLIC_POSTHOG_HOST?.trim() || 'https://us.i.posthog.com';

  posthog.init(key, {
    api_host: host,
    defaults: '2025-11-30',
    capture_pageview: false,
    capture_pageleave: true,
    autocapture: false,
    disable_session_recording: true,
    mask_all_text: true,
    mask_all_element_attributes: true,
    mask_personal_data_properties: true,
    respect_dnt: true,
    person_profiles: 'identified_only',
    persistence: 'localStorage+cookie',
    property_denylist: [
      '$ip',
      'email',
      'phone',
      'fullName',
      'full_name',
      'password',
      'otp',
      'access_token',
      'refresh_token',
      'id_token',
      'api_key',
      'rawText',
      'transcript',
    ],
    before_send: (event) => {
      if (!event) return null;
      if (!hasAnalyticsConsent()) return null;
      if (event.properties && typeof event.properties === 'object') {
        event.properties = sanitizePostHogProperties(event.properties);
      }
      return event;
    },
    loaded: (ph) => {
      if (!hasAnalyticsConsent()) {
        ph.opt_out_capturing();
      }
    },
  });

  initialized = true;
  return true;
}

export function setAnalyticsConsent(granted: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(CONSENT_STORAGE_KEY, granted ? 'granted' : 'denied');
  } catch {
    // Ignore storage errors in restricted environments
  }
  if (!initPostHog()) return;
  if (granted) {
    posthog.opt_in_capturing();
  } else {
    posthog.opt_out_capturing();
  }
}

export function capturePageView(url: string): void {
  if (!hasAnalyticsConsent() || !initPostHog()) return;
  const cleanUrl = scrubUrlQueryParams(url);
  posthog.capture('$pageview', {
    $current_url: cleanUrl,
    environment: getAnalyticsEnvironment(),
    source: 'web',
  });
}

export function identifyPostHogUser(
  userId: string,
  traits?: { role?: string | null; preferredLanguage?: string | null }
): void {
  if (!userId || !hasAnalyticsConsent() || !initPostHog()) return;
  const role = traits?.role || 'student';
  const preferredLanguage = traits?.preferredLanguage || 'en';
  const environment = getAnalyticsEnvironment();
  const metaKey = `${userId}:${role}:${preferredLanguage}:${environment}`;
  if (lastIdentifiedUserId === userId && lastIdentifiedMetaKey === metaKey) {
    return;
  }
  posthog.identify(userId, {
    role,
    preferredLanguage,
    environment,
  });
  lastIdentifiedUserId = userId;
  lastIdentifiedMetaKey = metaKey;
}

export function resetPostHogUser(): void {
  lastIdentifiedUserId = null;
  lastIdentifiedMetaKey = null;
  if (!initialized) return;
  posthog.reset();
}

export function trackEvent(
  eventName: NexteRaSEventName,
  properties?: Record<string, string | number | boolean | null | undefined>
): void {
  if (!hasAnalyticsConsent() || !initPostHog()) return;
  const safeProps = sanitizePostHogProperties({
    ...(properties ?? {}),
    environment: getAnalyticsEnvironment(),
    source: 'web',
  });
  posthog.capture(eventName, safeProps);
}
