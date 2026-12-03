import * as Sentry from '@sentry/nextjs';
import { getSharedSentryOptions } from '@/lib/observability/sentry-scrub';

const opts = getSharedSentryOptions();

Sentry.init({
  ...opts,
  replaysSessionSampleRate: 0,
  replaysOnErrorSampleRate: 0,
});

export const onRouterTransitionStart = Sentry.captureRouterTransitionStart;
