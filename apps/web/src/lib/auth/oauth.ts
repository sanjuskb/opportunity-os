import type { OAuthProviderId } from '@opportunity-os/shared-types';

export interface OAuthProviderSpec {
  id: OAuthProviderId;
  label: string;
}

export const OAUTH_PROVIDERS: readonly OAuthProviderSpec[] = [
  { id: 'google', label: 'Google' },
  { id: 'github', label: 'GitHub' },
  { id: 'linkedin_oidc', label: 'LinkedIn' },
] as const;

export function extractOAuthProfileFields(metadata: Record<string, unknown> | undefined | null): {
  fullName?: string;
  avatarUrl?: string;
} {
  if (!metadata) return {};
  const str = (v: unknown): string | undefined =>
    typeof v === 'string' && v.trim() ? v.trim() : undefined;
  const given = str(metadata.given_name);
  const family = str(metadata.family_name);
  const combinedName = [given, family].filter(Boolean).join(' ').trim() || undefined;
  const fullName =
    str(metadata.full_name) ||
    str(metadata.name) ||
    str(metadata.user_name) ||
    str(metadata.preferred_username) ||
    combinedName;
  const avatarUrl = str(metadata.avatar_url) || str(metadata.picture);
  return {
    ...(fullName ? { fullName } : {}),
    ...(avatarUrl ? { avatarUrl } : {}),
  };
}

export function formatAuthDeliveryError(rawMessage: string): string {
  const low = rawMessage.toLowerCase();
  if (low.includes('error sending') || low.includes('smtp')) {
    return (
      'Verification email delivery failed via Supabase SMTP (upstream mailer rejected sending). ' +
      'Please verify Supabase Auth SMTP settings or continue with Google or LinkedIn OAuth.'
    );
  }
  if (low.includes('rate limit') || low.includes('over_email_send_rate_limit')) {
    return 'Too many verification emails requested recently. Wait 60 seconds before requesting another code, or sign in with Google or LinkedIn.';
  }
  if (
    low.includes('otp_expired') ||
    low.includes('expired') ||
    (low.includes('invalid') && (low.includes('otp') || low.includes('token') || low.includes('code') || low.includes('link')))
  ) {
    return 'This verification or reset link/code is invalid or expired (or was pre-scanned by an email filter). Request a fresh link or use the 6-digit code from your email.';
  }
  if (low.includes('same_password') || low.includes('different from the old password')) {
    return 'Choose a new password that is different from your previous password.';
  }
  if (low.includes('weak_password') || low.includes('password should contain')) {
    return 'Password is too weak. Use at least 8 characters with uppercase, lowercase, digits, and symbols.';
  }
  return rawMessage;
}

export const MIN_PASSWORD_LENGTH = 8;
export const PASSWORD_REQUIREMENTS_HINT =
  'Minimum 8 characters with lowercase, uppercase letters, digits, and symbols recommended.';

export interface ParsedAuthHash {
  error: string | null;
  errorCode: string | null;
  errorDescription: string | null;
  type: string | null;
  hasAccessToken: boolean;
}

/**
 * Parse Supabase OAuth / magic link / recovery hash fragments safely in the browser.
 */
export function parseAuthHashParams(hash: string): ParsedAuthHash {
  const cleaned = hash.startsWith('#') ? hash.slice(1) : hash;
  const params = new URLSearchParams(cleaned);
  return {
    error: params.get('error'),
    errorCode: params.get('error_code'),
    errorDescription: params.get('error_description'),
    type: params.get('type'),
    hasAccessToken: Boolean(params.get('access_token')),
  };
}

/**
 * Identify whether an auth callback redirect target belongs to password recovery.
 */
export function isRecoveryRedirectTarget(rawNext: string | null | undefined): boolean {
  if (!rawNext) return false;
  const trimmed = rawNext.trim();
  return (
    trimmed === '/reset-password' ||
    trimmed.startsWith('/reset-password?') ||
    trimmed.startsWith('/settings?recovery=1')
  );
}

/**
 * Validate password creation or recovery inputs consistently across auth pages.
 */
export function validatePasswordUpdate(
  password: string,
  confirmPassword?: string
): string | null {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
  }
  if (confirmPassword !== undefined && password !== confirmPassword) {
    return 'Passwords do not match.';
  }
  return null;
}
