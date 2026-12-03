import * as Sentry from '@sentry/nextjs';
import { getSharedSentryOptions } from './src/lib/observability/sentry-scrub';

Sentry.init({
  ...getSharedSentryOptions(),
  includeLocalVariables: false,
});
