'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, CheckCircle2, KeyRound } from 'lucide-react';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import { formatAuthDeliveryError } from '@/lib/auth/oauth';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

export default function ForgotPasswordPage() {
  const router = useRouter();
  const isConfigured = Boolean(getSupabasePublicConfig());
  const [email, setEmail] = useState('');
  const [recoveryOtp, setRecoveryOtp] = useState('');
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const dispatchRecoveryEmail = async (trimmedEmail: string) => {
    const supabase = createClient();
    const recoveryNext = encodeURIComponent('/reset-password');
    const { error } = await supabase.auth.resetPasswordForEmail(trimmedEmail, {
      redirectTo: `${window.location.origin}/auth/callback?next=${recoveryNext}`,
    });
    if (error) {
      setErrorMsg(formatAuthDeliveryError(error.message));
      return false;
    }
    setCooldown(60);
    return true;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    if (!isConfigured) {
      setErrorMsg('Supabase public configuration is not available in this environment.');
      return;
    }
    const trimmedEmail = email.trim();
    setSubmitting(true);
    try {
      const ok = await dispatchRecoveryEmail(trimmedEmail);
      if (ok) {
        setIsSubmitted(true);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to dispatch reset link.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyRecoveryOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    const cleanedOtp = recoveryOtp.replace(/\D/g, '').slice(0, 6);
    if (cleanedOtp.length !== 6) {
      setErrorMsg('Enter the 6-digit recovery code from your email.');
      return;
    }
    if (!isConfigured) {
      setErrorMsg('Supabase public configuration is not available.');
      return;
    }
    setVerifyingOtp(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.verifyOtp({
        email: email.trim(),
        token: cleanedOtp,
        type: 'recovery',
      });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        return;
      }
      router.push('/reset-password');
      router.refresh();
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Recovery code verification failed.');
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleResend = async () => {
    if (cooldown > 0 || submitting || !isConfigured) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setSubmitting(true);
    try {
      const ok = await dispatchRecoveryEmail(email.trim());
      if (ok) {
        setStatusMsg(`Recovery email resent to ${email.trim()}.`);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to resend recovery email.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col justify-center items-center px-4 py-12 relative overflow-hidden">
      <div className="w-full max-w-md space-y-6 relative z-10">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2">
            <span className="text-2xl font-black text-white">
              Nexte<span className="text-cyan-400">RaS</span>
            </span>
          </Link>
          <h1 className="text-xl font-bold text-white">Reset Your Password</h1>
          <p className="text-xs text-slate-400">Enter your registered email to receive a secure recovery link.</p>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 shadow-2xl space-y-4">
          {errorMsg && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-3 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}

          {statusMsg && (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/30 p-3 text-xs text-emerald-200">
              {statusMsg}
            </div>
          )}

          {isSubmitted ? (
            <div className="space-y-4 py-2">
              <div className="text-center space-y-2">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-950/80 border border-emerald-500/40 text-emerald-400">
                  <CheckCircle2 className="h-6 w-6" />
                </div>
                <h2 className="text-sm font-bold text-white">Recovery Link Dispatched</h2>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Check <span className="text-cyan-300">{email}</span> and click the recovery link or enter the 6-digit recovery code below.
                </p>
              </div>

              <form onSubmit={handleVerifyRecoveryOtp} className="space-y-3 pt-2 border-t border-slate-800/80">
                <label
                  htmlFor="forgot-recovery-otp"
                  className="block text-xs font-semibold uppercase tracking-wider text-slate-400"
                >
                  6-Digit Recovery Code
                </label>
                <input
                  id="forgot-recovery-otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={recoveryOtp}
                  onChange={(e) => setRecoveryOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  placeholder="000000"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-center text-lg font-mono tracking-[0.4em] text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                />
                <Button
                  type="submit"
                  variant="glow"
                  size="sm"
                  className="w-full"
                  isLoading={verifyingOtp}
                  disabled={verifyingOtp || recoveryOtp.length !== 6}
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  <span>Verify Recovery Code &amp; Reset Password</span>
                </Button>
              </form>

              <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
                <button
                  type="button"
                  disabled={cooldown > 0 || submitting}
                  onClick={handleResend}
                  className="hover:text-slate-200 disabled:opacity-50"
                >
                  {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend email'}
                </button>
                <Link href="/login" className="text-cyan-400 hover:underline">
                  Return to Sign In
                </Link>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                label="Registered College / Corporate Email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="name@college.edu.in"
              />
              <Button type="submit" variant="primary" size="md" className="w-full" isLoading={submitting}>
                <span>Send Recovery Instructions</span>
              </Button>
              <div className="text-center pt-2">
                <Link href="/login" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white">
                  <ArrowLeft className="h-3.5 w-3.5" />
                  <span>Back to Sign In</span>
                </Link>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
