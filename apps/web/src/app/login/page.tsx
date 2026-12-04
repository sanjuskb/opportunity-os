'use client';

import React, { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowRight, ShieldCheck, Mail, KeyRound } from 'lucide-react';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import { resolvePostAuthRoute, sanitizeNextPath } from '@/lib/auth/redirect';
import { formatAuthDeliveryError, parseAuthHashParams } from '@/lib/auth/oauth';
import { useAuth } from '@/components/auth/AuthProvider';
import { OAuthButtons } from '@/components/auth/OAuthButtons';
import { trackEvent } from '@/lib/observability/posthog';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

const RESEND_COOLDOWN_SECONDS = 60;

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { apiClient } = useAuth();
  const rawNextParam = searchParams.get('next');
  const nextPath = sanitizeNextPath(rawNextParam, '/overview');
  const urlError = searchParams.get('error');
  const isConfigured = Boolean(getSupabasePublicConfig());

  const [authMethod, setAuthMethod] = useState<'password' | 'otp'>('password');
  const [step, setStep] = useState<'email' | 'otp'>('email');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [otp, setOtp] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [loadingOtp, setLoadingOtp] = useState(false);
  const [needsConfirmEmail, setNeedsConfirmEmail] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [showRecoveryShortcut, setShowRecoveryShortcut] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const navigatingRef = useRef(false);

  useEffect(() => {
    const hashInfo =
      typeof window !== 'undefined' ? parseAuthHashParams(window.location.hash) : null;
    if (hashInfo?.errorCode || hashInfo?.errorDescription || hashInfo?.error) {
      const raw = hashInfo.errorDescription || hashInfo.errorCode || hashInfo.error || '';
      setErrorMessage(formatAuthDeliveryError(raw));
      if (hashInfo.errorCode === 'otp_expired') {
        setShowRecoveryShortcut(true);
      }
      return;
    }
    if (urlError) {
      if (urlError === 'oauth_exchange_failed' || urlError === 'email_verification_failed') {
        setErrorMessage('Verification link could not be completed or expired. Please request a fresh link or code.');
      } else {
        setErrorMessage('Authentication could not be completed. Please try again.');
      }
    }
  }, [urlError]);

  const navigateAfterAuth = useCallback(
    async (accessToken?: string) => {
      if (navigatingRef.current) return;
      navigatingRef.current = true;
      trackEvent('user_logged_in', { method: authMethod });
      let dest = nextPath;
      if (accessToken) {
        apiClient.setToken(accessToken);
      }
      try {
        const profile = await apiClient.getMyProfile();
        dest = resolvePostAuthRoute({
          userRole: profile.userRole,
          onboardingCompleted: profile.onboardingCompleted,
          requestedNext: rawNextParam ? nextPath : null,
        });
      } catch {
        dest = rawNextParam ? nextPath : '/onboarding';
      }
      router.push(dest);
      router.refresh();
    },
    [apiClient, authMethod, nextPath, rawNextParam, router]
  );

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  // Automatically complete sign-in if the user verifies via Magic Link in another tab.
  useEffect(() => {
    if (!isConfigured) return;
    const supabase = createClient();
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === 'PASSWORD_RECOVERY') {
        router.push('/reset-password');
        return;
      }
      if ((event === 'SIGNED_IN' || event === 'TOKEN_REFRESHED') && session) {
        void navigateAfterAuth(session.access_token);
      }
    });
    return () => subscription.unsubscribe();
  }, [isConfigured, navigateAfterAuth, router]);

  async function dispatchEmailOtp(trimmedEmail: string) {
    const supabase = createClient();
    const emailRedirectTo = rawNextParam
      ? `${window.location.origin}/auth/callback?next=${encodeURIComponent(nextPath)}`
      : `${window.location.origin}/auth/callback`;
    const { error } = await supabase.auth.signInWithOtp({
      email: trimmedEmail,
      options: {
        shouldCreateUser: true,
        emailRedirectTo,
      },
    });
    if (!error) {
      setStep('otp');
      setCooldown(RESEND_COOLDOWN_SECONDS);
      setStatusMessage(
        `Sign-in email sent to ${trimmedEmail}. Click the sign-in link in your inbox, or enter a 6-digit OTP code if included in your email.`
      );
      return;
    }
    setErrorMessage(formatAuthDeliveryError(error.message));
  }

  async function handleSendOtp(e: React.FormEvent) {
    e.preventDefault();
    if (!isConfigured) {
      setErrorMessage('Supabase public environment variables are not configured.');
      return;
    }
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setErrorMessage('Please enter your email address.');
      return;
    }

    setErrorMessage(null);
    setStatusMessage(null);
    setNeedsConfirmEmail(false);
    setLoadingOtp(true);
    try {
      const supabase = createClient();
      if (authMethod === 'password') {
        if (!password) {
          setErrorMessage('Please enter your password.');
          return;
        }
        const { data, error } = await supabase.auth.signInWithPassword({
          email: trimmedEmail,
          password,
        });
        if (error) {
          if (error.message.toLowerCase().includes('email not confirmed')) {
            setNeedsConfirmEmail(true);
          }
          setErrorMessage(error.message);
          return;
        }
        setStatusMessage('Signed in successfully. Redirecting...');
        await navigateAfterAuth(data.session?.access_token);
        return;
      }

      await dispatchEmailOtp(trimmedEmail);
    } catch (err) {
      setErrorMessage(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Failed to sign in.');
    } finally {
      setLoadingOtp(false);
    }
  }

  async function handleVerifyOtp(e: React.FormEvent) {
    e.preventDefault();
    const cleanedOtp = otp.replace(/\D/g, '').slice(0, 6);
    if (cleanedOtp.length !== 6) {
      setErrorMessage('Enter the 6-digit verification code from your email.');
      return;
    }

    setErrorMessage(null);
    setStatusMessage(null);
    setLoadingOtp(true);
    try {
      const supabase = createClient();
      const { data, error } = await supabase.auth.verifyOtp({
        email: email.trim(),
        token: cleanedOtp,
        type: needsConfirmEmail ? 'signup' : 'email',
      });
      if (error) {
        setErrorMessage(formatAuthDeliveryError(error.message));
        return;
      }
      setStatusMessage('Signed in successfully. Redirecting...');
      await navigateAfterAuth(data.session?.access_token);
    } catch (err) {
      setErrorMessage(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Verification failed.');
    } finally {
      setLoadingOtp(false);
    }
  }

  async function handleResendOtp() {
    if (cooldown > 0 || loadingOtp || !isConfigured) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setLoadingOtp(true);
    try {
      await dispatchEmailOtp(email.trim());
    } catch (err) {
      setErrorMessage(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Failed to resend code.');
    } finally {
      setLoadingOtp(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col justify-center items-center px-4 py-12 relative overflow-hidden">
      <div className="absolute top-1/3 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[300px] bg-indigo-600/15 blur-[120px] rounded-full pointer-events-none" />

      <div className="w-full max-w-md space-y-6 relative z-10">
        {/* Brand Header */}
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600/20 border border-indigo-500/40 shadow-md">
              <span className="h-2.5 w-2.5 rounded-full bg-cyan-400 animate-pulse" />
            </div>
            <span className="text-2xl font-black tracking-tight text-white">
              Nexte<span className="text-cyan-400">RaS</span>
            </span>
          </Link>
          <h1 className="text-xl font-bold tracking-tight text-white">Sign In to Your Workspace</h1>
          <p className="text-xs text-slate-400">
            Continue with Google, GitHub, LinkedIn, password, email verification link, or Supabase OTP.
          </p>
        </div>

        {/* Auth Card */}
        <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 shadow-2xl space-y-5">
          {!isConfigured && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-300">
              Authentication is awaiting <code>NEXT_PUBLIC_SUPABASE_URL</code> and{' '}
              <code>NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY</code> configuration.
            </div>
          )}

          {errorMessage && (
            <div
              role="alert"
              className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300 space-y-2"
            >
              <div>{errorMessage}</div>
              {showRecoveryShortcut && (
                <div>
                  <Link href="/reset-password" className="text-cyan-300 underline font-semibold">
                    Open Password Reset / Enter 6-Digit Recovery Code →
                  </Link>
                </div>
              )}
              {needsConfirmEmail && email.trim() && (
                <button
                  type="button"
                  disabled={loadingOtp}
                  onClick={() => {
                    setAuthMethod('otp');
                    setErrorMessage(null);
                    setLoadingOtp(true);
                    void dispatchEmailOtp(email.trim()).finally(() => setLoadingOtp(false));
                  }}
                  className="inline-flex items-center rounded bg-rose-500/20 border border-rose-400/40 px-2.5 py-1 text-[11px] font-semibold text-rose-100 hover:bg-rose-500/30"
                >
                  Send Verification Link / Code Instead
                </button>
              )}
            </div>
          )}

          {statusMessage && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-300">
              {statusMessage}
            </div>
          )}

          <OAuthButtons
            nextPath={rawNextParam ? nextPath : ''}
            mode="signin"
            disabled={loadingOtp}
            isConfigured={isConfigured}
            onStart={() => {
              setStatusMessage(null);
            }}
            onError={setErrorMessage}
          />

          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-slate-800" />
            <span className="mx-3 text-xs uppercase tracking-wider text-slate-500">or</span>
            <div className="flex-grow border-t border-slate-800" />
          </div>

          {step === 'email' ? (
            <form onSubmit={handleSendOtp} className="space-y-4">
              <div className="grid grid-cols-2 gap-2 p-1 rounded-lg border border-slate-800 bg-[#0B0F19]">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMethod('password');
                    setErrorMessage(null);
                  }}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded text-xs font-semibold transition ${
                    authMethod === 'password'
                      ? 'bg-slate-800 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  <span>Password</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAuthMethod('otp');
                    setErrorMessage(null);
                  }}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded text-xs font-semibold transition ${
                    authMethod === 'otp'
                      ? 'bg-slate-800 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Mail className="h-3.5 w-3.5" />
                  <span>Email Link / OTP</span>
                </button>
              </div>

              <Input
                label="College or Organization Email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="name@college.edu.in"
              />

              {authMethod === 'password' && (
                <div className="space-y-1">
                  <Input
                    label="Password"
                    type="password"
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    placeholder="••••••••"
                  />
                  <div className="text-right">
                    <Link href="/forgot-password" className="text-[11px] text-cyan-400 hover:underline">
                      Forgot password?
                    </Link>
                  </div>
                </div>
              )}

              <Button
                type="submit"
                variant="glow"
                size="md"
                className="w-full"
                isLoading={loadingOtp}
                disabled={loadingOtp || !isConfigured}
              >
                <Mail className="h-4 w-4" />
                <span>
                  {loadingOtp
                    ? authMethod === 'password'
                      ? 'Signing In...'
                      : 'Sending Verification...'
                    : authMethod === 'password'
                    ? 'Sign In to Dashboard'
                    : 'Continue with Email Link / OTP'}
                </span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </form>
          ) : (
            <form onSubmit={handleVerifyOtp} className="space-y-4">
              <div className="space-y-1.5">
                <label
                  htmlFor="otp"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-400"
                >
                  6-Digit Verification Code
                </label>
                <input
                  id="otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  required
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  placeholder="000000"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-center text-lg font-mono tracking-[0.4em] text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                />
              </div>

              <Button
                type="submit"
                variant="glow"
                size="md"
                className="w-full"
                isLoading={loadingOtp}
                disabled={loadingOtp || otp.length !== 6}
              >
                <KeyRound className="h-4 w-4" />
                <span>{loadingOtp ? 'Verifying...' : 'Verify 6-Digit Code'}</span>
              </Button>

              <div className="flex items-center justify-between text-xs text-slate-400">
                <button
                  type="button"
                  onClick={() => {
                    setStep('email');
                    setOtp('');
                    setErrorMessage(null);
                    setStatusMessage(null);
                  }}
                  className="hover:text-slate-200 underline"
                >
                  Change email
                </button>
                <button
                  type="button"
                  disabled={cooldown > 0 || loadingOtp}
                  onClick={handleResendOtp}
                  className="hover:text-slate-200 disabled:opacity-50"
                >
                  {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend code'}
                </button>
              </div>
            </form>
          )}

          <div className="pt-2 text-center text-xs text-slate-400 border-t border-slate-800/80">
            <span>New to NexteRaS? </span>
            <Link href="/register" className="text-cyan-400 font-semibold hover:underline">
              Create an Account
            </Link>
          </div>
        </div>

        {/* Security & Verification Footnote */}
        <div className="flex items-center justify-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>AICTE &amp; UGC Accredited Verification Network</span>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen flex items-center justify-center bg-[#090D16] text-slate-400 text-sm">
          Loading sign-in...
        </main>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
