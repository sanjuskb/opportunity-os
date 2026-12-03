'use client';

import React, { Suspense, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { ArrowLeft, CheckCircle2, KeyRound, Mail, ShieldCheck } from 'lucide-react';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import {
  formatAuthDeliveryError,
  MIN_PASSWORD_LENGTH,
  parseAuthHashParams,
  PASSWORD_REQUIREMENTS_HINT,
  validatePasswordUpdate,
} from '@/lib/auth/oauth';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

type ResetStage = 'loading' | 'confirm_token' | 'form' | 'request_or_otp' | 'success';

function ResetPasswordContent() {
  const searchParams = useSearchParams();
  const isConfigured = Boolean(getSupabasePublicConfig());

  const tokenHashParam = searchParams.get('token_hash');
  const typeParam = searchParams.get('type');
  const codeParam = searchParams.get('code');
  const errorParam = searchParams.get('error');

  const [stage, setStageState] = useState<ResetStage>('loading');
  const stageRef = useRef<ResetStage>('loading');
  const setStage = (nextStage: ResetStage) => {
    stageRef.current = nextStage;
    setStageState(nextStage);
  };
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const codeAttemptedRef = useRef(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  useEffect(() => {
    if (!isConfigured) {
      setErrorMsg('Supabase public configuration is unavailable in this environment.');
      setStage('request_or_otp');
      return;
    }

    const supabase = createClient();
    let active = true;

    const hashInfo =
      typeof window !== 'undefined' ? parseAuthHashParams(window.location.hash) : null;

    if (hashInfo?.errorCode || hashInfo?.error || errorParam) {
      const raw =
        hashInfo?.errorDescription ||
        hashInfo?.errorCode ||
        hashInfo?.error ||
        (errorParam === 'recovery_link_expired'
          ? 'otp_expired'
          : 'This reset link is invalid or expired.');
      setErrorMsg(formatAuthDeliveryError(raw));
    }

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      if (!active) return;
      if (
        event === 'PASSWORD_RECOVERY' ||
        (event === 'SIGNED_IN' && session && stageRef.current !== 'success')
      ) {
        setErrorMsg(null);
        setStage('form');
      }
    });

    async function bootstrap() {
      // Scanner-proof confirmation step: wait for explicit user click before calling verifyOtp with token_hash.
      if (tokenHashParam && (!typeParam || typeParam === 'recovery')) {
        if (!active) return;
        setErrorMsg(null);
        setStage('confirm_token');
        return;
      }

      if (codeParam && !codeAttemptedRef.current) {
        codeAttemptedRef.current = true;
        const { error } = await supabase.auth.exchangeCodeForSession(codeParam);
        if (!active) return;
        if (!error) {
          setErrorMsg(null);
          setStage('form');
          return;
        }
        setErrorMsg(formatAuthDeliveryError(error.message));
        setStage('request_or_otp');
        return;
      }

      const {
        data: { session },
      } = await supabase.auth.getSession();
      if (!active) return;

      if (session) {
        setEmail((prev) => prev || session.user.email || '');
        setStage('form');
        return;
      }

      if (hashInfo?.hasAccessToken && hashInfo.type === 'recovery') {
        setStage('form');
        return;
      }

      setStage('request_or_otp');
    }

    void bootstrap();

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, [codeParam, errorParam, isConfigured, tokenHashParam, typeParam]);

  async function handleConfirmTokenHash() {
    if (!tokenHashParam || !isConfigured) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setBusy(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.verifyOtp({
        token_hash: tokenHashParam,
        type: 'recovery',
      });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        setStage('request_or_otp');
        return;
      }
      setStatusMsg('Recovery link verified. Enter and confirm your new password below.');
      setStage('form');
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to verify recovery link.'
      );
      setStage('request_or_otp');
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyRecoveryOtp(e: React.FormEvent) {
    e.preventDefault();
    const cleanedOtp = otp.replace(/\D/g, '').slice(0, 6);
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setErrorMsg('Enter your registered email address.');
      return;
    }
    if (cleanedOtp.length !== 6) {
      setErrorMsg('Enter the 6-digit recovery code from your email.');
      return;
    }
    setErrorMsg(null);
    setStatusMsg(null);
    setBusy(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.verifyOtp({
        email: trimmedEmail,
        token: cleanedOtp,
        type: 'recovery',
      });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        return;
      }
      setStatusMsg('6-digit recovery code verified. Set your new password below.');
      setStage('form');
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? formatAuthDeliveryError(err.message) : 'Recovery verification failed.'
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleResendRecovery() {
    if (cooldown > 0 || busy || !isConfigured) return;
    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setErrorMsg('Enter your registered email address to receive a recovery link or code.');
      return;
    }
    setErrorMsg(null);
    setStatusMsg(null);
    setBusy(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.resetPasswordForEmail(trimmedEmail, {
        redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent('/reset-password')}`,
      });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        return;
      }
      setCooldown(60);
      setStatusMsg(
        `Fresh password reset instructions dispatched to ${trimmedEmail}. Check your inbox for the reset link or 6-digit code.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to resend recovery email.'
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleUpdatePassword(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);

    const validationError = validatePasswordUpdate(newPassword, confirmPassword);
    if (validationError) {
      setErrorMsg(validationError);
      return;
    }
    if (!isConfigured) {
      setErrorMsg('Supabase public configuration is unavailable.');
      return;
    }

    setBusy(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        return;
      }
      setNewPassword('');
      setConfirmPassword('');
      setStage('success');
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to update password.'
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col justify-center items-center px-4 py-12 relative overflow-hidden">
      <div className="w-full max-w-md space-y-6 relative z-10">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2">
            <span className="text-2xl font-black text-white">
              Nexte<span className="text-cyan-400">RaS</span>
            </span>
          </Link>
          <h1 className="text-xl font-bold text-white">Choose a New Password</h1>
          <p className="text-xs text-slate-400">
            Verify your recovery link or 6-digit code and set a new NexteRaS sign-in password.
          </p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 shadow-2xl space-y-4">
          {errorMsg && (
            <div
              role="alert"
              className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-3 text-xs text-rose-200 leading-relaxed"
            >
              {errorMsg}
            </div>
          )}

          {statusMsg && (
            <div
              role="status"
              className="rounded-lg border border-emerald-500/40 bg-emerald-950/30 p-3 text-xs text-emerald-200 leading-relaxed"
            >
              {statusMsg}
            </div>
          )}

          {stage === 'loading' && (
            <p className="text-xs text-slate-300 text-center py-6">
              Checking password recovery session...
            </p>
          )}

          {stage === 'confirm_token' && (
            <div className="space-y-4 text-center py-2">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-cyan-950/70 border border-cyan-500/40 text-cyan-300">
                <ShieldCheck className="h-6 w-6" />
              </div>
              <div className="space-y-1">
                <h2 className="text-sm font-bold text-white">Confirm Recovery Link</h2>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Click below to verify your email recovery token and unlock the new password form.
                </p>
              </div>
              <Button
                type="button"
                variant="glow"
                size="md"
                className="w-full"
                isLoading={busy}
                onClick={handleConfirmTokenHash}
              >
                <KeyRound className="h-4 w-4" />
                <span>Verify Recovery Link &amp; Continue</span>
              </Button>
            </div>
          )}

          {stage === 'request_or_otp' && (
            <form onSubmit={handleVerifyRecoveryOtp} className="space-y-4">
              <Input
                label="Registered College / Corporate Email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="name@college.edu.in"
              />

              <div className="space-y-1.5">
                <label
                  htmlFor="reset-recovery-otp"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-400"
                >
                  6-Digit Recovery Code
                </label>
                <input
                  id="reset-recovery-otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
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
                isLoading={busy}
                disabled={busy || otp.length !== 6}
              >
                <KeyRound className="h-4 w-4" />
                <span>Verify 6-Digit Recovery Code</span>
              </Button>

              <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-xs">
                <button
                  type="button"
                  disabled={cooldown > 0 || busy}
                  onClick={handleResendRecovery}
                  className="inline-flex items-center gap-1.5 text-cyan-400 hover:underline disabled:opacity-50"
                >
                  <Mail className="h-3.5 w-3.5" />
                  <span>{cooldown > 0 ? `Resend in ${cooldown}s` : 'Send fresh reset email'}</span>
                </button>
                <Link href="/login" className="text-slate-400 hover:text-white">
                  Sign in with OTP instead
                </Link>
              </div>
            </form>
          )}

          {stage === 'form' && (
            <form onSubmit={handleUpdatePassword} className="space-y-4">
              <p className="text-[11px] text-slate-400">{PASSWORD_REQUIREMENTS_HINT}</p>
              <Input
                label="New Password"
                type="password"
                autoComplete="new-password"
                minLength={MIN_PASSWORD_LENGTH}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                placeholder="At least 8 characters"
              />
              <Input
                label="Confirm New Password"
                type="password"
                autoComplete="new-password"
                minLength={MIN_PASSWORD_LENGTH}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                placeholder="Re-enter new password"
              />
              <Button type="submit" variant="glow" size="md" className="w-full" isLoading={busy}>
                <KeyRound className="h-4 w-4" />
                <span>Save New Password</span>
              </Button>
            </form>
          )}

          {stage === 'success' && (
            <div className="text-center space-y-4 py-4">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-950/80 border border-emerald-500/40 text-emerald-400">
                <CheckCircle2 className="h-6 w-6" />
              </div>
              <div className="space-y-1">
                <h2 className="text-sm font-bold text-white">Password Updated Successfully</h2>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Your NexteRaS password has been updated. Continue to your workspace or test signing in with your new password.
                </p>
              </div>
              <div className="flex flex-col sm:flex-row gap-2.5 pt-2">
                <Link href="/overview" className="flex-1">
                  <Button variant="glow" size="sm" className="w-full">
                    Open Workspace
                  </Button>
                </Link>
                <Link href="/login" className="flex-1">
                  <Button variant="secondary" size="sm" className="w-full">
                    Go to Sign In
                  </Button>
                </Link>
              </div>
            </div>
          )}

          <div className="text-center pt-2 border-t border-slate-800/80">
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back to Sign In</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen flex items-center justify-center bg-[#090D16] text-slate-400 text-sm">
          Loading password recovery...
        </main>
      }
    >
      <ResetPasswordContent />
    </Suspense>
  );
}
