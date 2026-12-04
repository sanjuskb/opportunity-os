import { NextResponse } from 'next/server';
import type { EmailOtpType } from '@supabase/supabase-js';
import { createClient } from '@/lib/supabase/server';
import { resolvePostAuthRoute, sanitizeNextPath } from '@/lib/auth/redirect';
import { isRecoveryRedirectTarget } from '@/lib/auth/oauth';
import { buildSameOriginRedirectUrl } from '@/lib/auth/route-guard';

const VALID_OTP_TYPES = new Set<EmailOtpType>([
  'signup',
  'invite',
  'magiclink',
  'recovery',
  'email_change',
  'email',
]);

async function resolveCallbackDestination(
  supabase: Awaited<ReturnType<typeof createClient>>,
  rawNext: string | null,
  fallbackPath: string
): Promise<string> {
  if (isRecoveryRedirectTarget(rawNext)) {
    return sanitizeNextPath(rawNext, '/reset-password');
  }
  try {
    const {
      data: { user },
    } = await supabase.auth.getUser();
    if (user?.id) {
      const requestedRole =
        typeof user.user_metadata?.requested_role === 'string'
          ? user.user_metadata.requested_role
          : null;
      const { data, error } = await supabase
        .from('profiles')
        .select('user_role, onboarding_completed')
        .eq('id', user.id)
        .maybeSingle();
      if (!error && data) {
        return resolvePostAuthRoute({
          userRole: (data.user_role as string | undefined) ?? 'student',
          onboardingCompleted:
            typeof data.onboarding_completed === 'boolean' ? data.onboarding_completed : false,
          requestedNext: rawNext,
          requestedRole,
        });
      }
      return resolvePostAuthRoute({
        userRole: 'student',
        onboardingCompleted: false,
        requestedNext: rawNext,
        requestedRole,
      });
    }
  } catch {
    // Fall back safely to sanitized target or onboarding
  }
  return rawNext ? sanitizeNextPath(rawNext, fallbackPath) : fallbackPath;
}

export async function GET(request: Request) {
  const reqUrl = new URL(request.url);
  const { searchParams } = reqUrl;
  const code = searchParams.get('code');
  const tokenHash = searchParams.get('token_hash');
  const otpTypeRaw = searchParams.get('type');
  const rawNext = searchParams.get('next');
  const redirectTo = (pathAndQuery: string) =>
    NextResponse.redirect(
      buildSameOriginRedirectUrl(request.headers, reqUrl.protocol, reqUrl.host, pathAndQuery)
    );

  try {
    const supabase = await createClient();

    if (code) {
      const { error } = await supabase.auth.exchangeCodeForSession(code);
      if (error) {
        if (isRecoveryRedirectTarget(rawNext) || otpTypeRaw === 'recovery') {
          return redirectTo('/reset-password?error=recovery_link_expired');
        }
        return redirectTo('/login?error=oauth_exchange_failed');
      }
      const dest = await resolveCallbackDestination(supabase, rawNext, '/onboarding');
      return redirectTo(dest);
    }

    if (tokenHash && otpTypeRaw && VALID_OTP_TYPES.has(otpTypeRaw as EmailOtpType)) {
      if (otpTypeRaw === 'recovery') {
        // Defer OTP verification to client interaction on /reset-password so email GET scanners cannot consume token_hash.
        const params = new URLSearchParams({ token_hash: tokenHash, type: 'recovery' });
        return redirectTo(`/reset-password?${params.toString()}`);
      }
      const { error } = await supabase.auth.verifyOtp({
        token_hash: tokenHash,
        type: otpTypeRaw as EmailOtpType,
      });
      if (error) {
        return redirectTo('/login?error=email_verification_failed');
      }
      const dest = await resolveCallbackDestination(supabase, rawNext, '/onboarding');
      return redirectTo(dest);
    }

    if (isRecoveryRedirectTarget(rawNext) || otpTypeRaw === 'recovery') {
      return redirectTo('/reset-password?error=recovery_link_expired');
    }

    return redirectTo('/login?error=missing_oauth_code');
  } catch {
    return redirectTo('/login?error=auth_unavailable');
  }
}
