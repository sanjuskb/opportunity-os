import { NextResponse } from 'next/server';
import type { EmailOtpType } from '@supabase/supabase-js';
import { createClient } from '@/lib/supabase/server';
import { sanitizeNextPath, getDefaultWorkspaceRoute } from '@/lib/auth/redirect';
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
  if (rawNext) {
    return sanitizeNextPath(rawNext, fallbackPath);
  }
  try {
    const {
      data: { user },
    } = await supabase.auth.getUser();
    if (user?.id) {
      const { data } = await supabase
        .from('profiles')
        .select('user_role')
        .eq('id', user.id)
        .maybeSingle();
      return getDefaultWorkspaceRoute((data?.user_role as string | undefined) ?? null);
    }
  } catch {
    // Fall back safely to default workspace route
  }
  return fallbackPath;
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
      const dest = await resolveCallbackDestination(supabase, rawNext, '/overview');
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
      const dest = await resolveCallbackDestination(supabase, rawNext, '/overview');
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
