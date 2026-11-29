import { NextResponse } from 'next/server';
import type { EmailOtpType } from '@supabase/supabase-js';
import { createClient } from '@/lib/supabase/server';
import { sanitizeNextPath } from '@/lib/auth/redirect';

const VALID_OTP_TYPES = new Set<EmailOtpType>([
  'signup',
  'invite',
  'magiclink',
  'recovery',
  'email_change',
  'email',
]);

export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get('code');
  const tokenHash = searchParams.get('token_hash');
  const otpTypeRaw = searchParams.get('type');
  const nextPath = sanitizeNextPath(searchParams.get('next'), '/overview');

  try {
    const supabase = await createClient();

    if (code) {
      const { error } = await supabase.auth.exchangeCodeForSession(code);
      if (error) {
        return NextResponse.redirect(`${origin}/login?error=oauth_exchange_failed`);
      }
      return NextResponse.redirect(`${origin}${nextPath}`);
    }

    if (tokenHash && otpTypeRaw && VALID_OTP_TYPES.has(otpTypeRaw as EmailOtpType)) {
      const { error } = await supabase.auth.verifyOtp({
        token_hash: tokenHash,
        type: otpTypeRaw as EmailOtpType,
      });
      if (error) {
        return NextResponse.redirect(`${origin}/login?error=email_verification_failed`);
      }
      return NextResponse.redirect(`${origin}${nextPath}`);
    }

    return NextResponse.redirect(`${origin}/login?error=missing_oauth_code`);
  } catch {
    return NextResponse.redirect(`${origin}/login?error=auth_unavailable`);
  }
}
