'use client';

import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { GraduationCap, Building2, School, KeyRound, Mail } from 'lucide-react';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import { formatAuthDeliveryError, validatePasswordUpdate } from '@/lib/auth/oauth';
import { resolvePostAuthRoute } from '@/lib/auth/redirect';
import { useAuth } from '@/components/auth/AuthProvider';
import { OAuthButtons } from '@/components/auth/OAuthButtons';
import { trackEvent } from '@/lib/observability/posthog';
import { useMockStore } from '../../lib/mock-data/mockStore';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';

const RESEND_COOLDOWN_SECONDS = 60;

export default function RegisterPage() {
  const router = useRouter();
  const { apiClient } = useAuth();
  const isConfigured = Boolean(getSupabasePublicConfig());
  const { userRole, setUserRole, setActiveLanguage } = useMockStore();
  const navigatingRef = useRef(false);

  const navigateAfterRegister = React.useCallback(
    async (accessToken?: string, metaRequestedRole?: string) => {
      if (navigatingRef.current) return;
      navigatingRef.current = true;
      if (accessToken) {
        apiClient.setToken(accessToken);
      }
      const roleHint = metaRequestedRole || userRole;
      try {
        const profile = await apiClient.getMyProfile();
        const dest = resolvePostAuthRoute({
          userRole: profile.userRole,
          onboardingCompleted: profile.onboardingCompleted,
          requestedRole: roleHint,
        });
        router.push(dest);
        router.refresh();
      } catch {
        router.push(roleHint === 'company' ? '/company/verification' : '/onboarding');
        router.refresh();
      }
    },
    [apiClient, router, userRole]
  );

  const [authMethod, setAuthMethod] = useState<'password' | 'otp'>('password');
  const [step, setStep] = useState<'form' | 'otp'>('form');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [otp, setOtp] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [language, setLanguage] = useState<string>(APP_CONFIG.DEFAULT_LANGUAGE);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const signedUpTrackedRef = useRef(false);

  const trackSignupOnce = () => {
    if (signedUpTrackedRef.current) return;
    signedUpTrackedRef.current = true;
    trackEvent('user_signed_up', {
      method: authMethod,
      requestedRole: userRole,
    });
  };

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  // If the user clicks the Supabase confirmation link in another tab, advance immediately.
  useEffect(() => {
    if (!isConfigured) return;
    const supabase = createClient();
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      if ((event === 'SIGNED_IN' || event === 'USER_UPDATED') && session) {
        const reqRole =
          typeof session.user?.user_metadata?.requested_role === 'string'
            ? session.user.user_metadata.requested_role
            : undefined;
        void navigateAfterRegister(session.access_token, reqRole);
      }
    });
    return () => subscription.unsubscribe();
  }, [isConfigured, navigateAfterRegister]);

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    if (!isConfigured) {
      setErrorMsg('Supabase public credentials are not configured.');
      return;
    }
    const cleanEmail = email.trim();
    if (authMethod === 'password') {
      const passwordError = validatePasswordUpdate(password);
      if (passwordError) {
        setErrorMsg(passwordError);
        return;
      }
    }

    setIsLoading(true);
    try {
      const supabase = createClient();
      const emailRedirectTo =
        userRole === 'company'
          ? `${window.location.origin}/auth/callback?next=/company/verification`
          : `${window.location.origin}/auth/callback`;
      const userData = {
        full_name: fullName.trim(),
        preferred_language: language,
        requested_role: userRole,
        user_role: 'student',
      };
      setActiveLanguage(language as typeof APP_CONFIG.DEFAULT_LANGUAGE);

      if (authMethod === 'password') {
        const { data, error } = await supabase.auth.signUp({
          email: cleanEmail,
          password,
          options: {
            emailRedirectTo,
            data: userData,
          },
        });
        if (error) {
          setErrorMsg(formatAuthDeliveryError(error.message));
          return;
        }
        if (data.session) {
          trackSignupOnce();
          await navigateAfterRegister(data.session.access_token, userRole);
          return;
        }
        if (data.user && Array.isArray(data.user.identities) && data.user.identities.length === 0) {
          setErrorMsg('An account with this email already exists. Please sign in on the Login page.');
          return;
        }
        trackSignupOnce();
        setStatusMsg(
          `Verification email dispatched to ${cleanEmail}. Click the confirmation link in your inbox, or enter your 6-digit OTP code below.`
        );
        setCooldown(RESEND_COOLDOWN_SECONDS);
        setStep('otp');
      } else {
        const { error } = await supabase.auth.signInWithOtp({
          email: cleanEmail,
          options: {
            shouldCreateUser: true,
            emailRedirectTo,
            data: userData,
          },
        });
        if (error) {
          setErrorMsg(formatAuthDeliveryError(error.message));
          return;
        }
        trackSignupOnce();
        setStatusMsg(
          `Verification email sent to ${cleanEmail}. Enter the 6-digit OTP code from your email or click the confirmation link.`
        );
        setCooldown(RESEND_COOLDOWN_SECONDS);
        setStep('otp');
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Registration failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    const cleanedOtp = otp.replace(/\D/g, '').slice(0, 6);
    if (cleanedOtp.length !== 6) {
      setErrorMsg('Enter the 6-digit code from your email, or click the confirmation link in your inbox.');
      return;
    }
    setIsLoading(true);
    try {
      const supabase = createClient();
      const verifyType = (authMethod === 'password' ? 'signup' : 'email') as 'signup' | 'email';
      const { data, error } = await supabase.auth.verifyOtp({
        email: email.trim(),
        token: cleanedOtp,
        type: verifyType,
      });
      if (error) {
        setErrorMsg(formatAuthDeliveryError(error.message));
        return;
      }
      await navigateAfterRegister(data.session?.access_token, userRole);
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'OTP verification failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleResend = async () => {
    if (cooldown > 0 || isLoading || !isConfigured) return;
    setErrorMsg(null);
    setIsLoading(true);
    const cleanEmail = email.trim();
    try {
      const supabase = createClient();
      const emailRedirectTo =
        userRole === 'company'
          ? `${window.location.origin}/auth/callback?next=/company/verification`
          : `${window.location.origin}/auth/callback`;
      if (authMethod === 'password') {
        const { error } = await supabase.auth.resend({
          type: 'signup',
          email: cleanEmail,
          options: { emailRedirectTo },
        });
        if (error) {
          setErrorMsg(formatAuthDeliveryError(error.message));
          return;
        }
      } else {
        const { error } = await supabase.auth.signInWithOtp({
          email: cleanEmail,
          options: { shouldCreateUser: true, emailRedirectTo },
        });
        if (error) {
          setErrorMsg(formatAuthDeliveryError(error.message));
          return;
        }
      }
      setCooldown(RESEND_COOLDOWN_SECONDS);
      setStatusMsg(`Verification resent to ${cleanEmail}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? formatAuthDeliveryError(err.message) : 'Could not resend verification.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col justify-center items-center px-4 py-12 relative overflow-hidden">
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[550px] h-[320px] bg-cyan-600/10 blur-[130px] rounded-full pointer-events-none" />

      <div className="w-full max-w-lg space-y-6 relative z-10">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600/20 border border-indigo-500/40">
              <span className="h-2.5 w-2.5 rounded-full bg-cyan-400 animate-pulse" />
            </div>
            <span className="text-2xl font-black tracking-tight text-white">
              Nexte<span className="text-cyan-400">RaS</span>
            </span>
          </Link>
          <h1 className="text-xl font-bold tracking-tight text-white">Create Your Account</h1>
          <p className="text-xs text-slate-400">
            Discover internships and fellowships across 9 Indian regional languages.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2 p-1 rounded-xl border border-slate-800 bg-[#0B0F19]">
          <button
            type="button"
            onClick={() => setUserRole('student')}
            className={`flex items-center justify-center gap-1.5 py-2.5 rounded-lg text-xs font-semibold transition ${
              userRole === 'student'
                ? 'bg-cyan-950 text-cyan-300 border border-cyan-800'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <GraduationCap className="h-4 w-4" />
            <span>Student</span>
          </button>
          <button
            type="button"
            onClick={() => setUserRole('company')}
            className={`flex items-center justify-center gap-1.5 py-2.5 rounded-lg text-xs font-semibold transition ${
              userRole === 'company'
                ? 'bg-blue-950 text-blue-300 border border-blue-800'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <Building2 className="h-4 w-4" />
            <span>Company</span>
          </button>
          <button
            type="button"
            onClick={() => setUserRole('university')}
            className={`flex items-center justify-center gap-1.5 py-2.5 rounded-lg text-xs font-semibold transition ${
              userRole === 'university'
                ? 'bg-emerald-950 text-emerald-300 border border-emerald-800'
                : 'text-slate-400 hover:text-white'
            }`}
          >
            <School className="h-4 w-4" />
            <span>University</span>
          </button>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 shadow-2xl space-y-4">
          {errorMsg && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-3 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}
          {statusMsg && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3 text-xs text-emerald-200">
              {statusMsg}
            </div>
          )}

          {step === 'form' && (
            <>
              <OAuthButtons
                nextPath={userRole === 'company' ? '/company/verification' : ''}
                mode="signup"
                disabled={isLoading}
                isConfigured={isConfigured}
                onStart={() => {
                  setStatusMsg(null);
                }}
                onError={setErrorMsg}
              />
              <div className="relative flex items-center py-1">
                <div className="flex-grow border-t border-slate-800" />
                <span className="mx-3 text-[11px] uppercase tracking-wider text-slate-500">
                  or create with email
                </span>
                <div className="flex-grow border-t border-slate-800" />
              </div>
            </>
          )}

          {step === 'form' ? (
            <form onSubmit={handleRegisterSubmit} className="space-y-4">
              <div className="grid grid-cols-2 gap-2 p-1 rounded-lg border border-slate-800 bg-[#0B0F19]">
                <button
                  type="button"
                  onClick={() => setAuthMethod('password')}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded text-xs font-semibold transition ${
                    authMethod === 'password'
                      ? 'bg-slate-800 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  <span>Email + Password</span>
                </button>
                <button
                  type="button"
                  onClick={() => setAuthMethod('otp')}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded text-xs font-semibold transition ${
                    authMethod === 'otp'
                      ? 'bg-slate-800 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Mail className="h-3.5 w-3.5" />
                  <span>Magic Link / OTP</span>
                </button>
              </div>

              <Input
                label="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                placeholder="Full Name (e.g. Aarav Sharma)"
              />
              <Input
                label="College or Organization Email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="name@college.edu.in"
              />
              {authMethod === 'password' && (
                <Input
                  label="Password (min. 8 characters)"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  placeholder="••••••••"
                />
              )}
              <Select
                label="Preferred Operating & Voice Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                options={APP_CONFIG.SUPPORTED_LANGUAGES.map((l) => ({
                  value: l.code,
                  label: `${l.name} (${l.native})`,
                }))}
              />
              <Button type="submit" variant="glow" size="md" className="w-full" isLoading={isLoading}>
                <span>
                  {authMethod === 'password'
                    ? 'Create Account & Verify Email'
                    : 'Send Verification Link or Code'}
                </span>
              </Button>
            </form>
          ) : (
            <form onSubmit={handleVerifyOtp} className="space-y-4">
              <div className="rounded-lg border border-cyan-500/20 bg-cyan-950/20 p-3 text-xs text-slate-300 space-y-1">
                <p>
                  We sent verification instructions to <span className="text-cyan-300">{email}</span>.
                </p>
                <p className="text-[11px] text-slate-400">
                  If your email contains a confirmation link button, click it to go straight to Onboarding.
                  If your Supabase template includes a 6-digit OTP token, enter it below.
                </p>
              </div>
              <Input
                label="6-Digit Verification Code (if received)"
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
                inputMode="numeric"
                maxLength={6}
                placeholder="123456"
              />
              <Button type="submit" variant="glow" size="md" className="w-full" isLoading={isLoading}>
                <span>Verify 6-Digit Code &amp; Continue</span>
              </Button>
              <div className="flex items-center justify-between text-xs text-slate-400">
                <button
                  type="button"
                  onClick={() => {
                    setStep('form');
                    setOtp('');
                    setErrorMsg(null);
                  }}
                  className="hover:text-white"
                >
                  Change email
                </button>
                <button
                  type="button"
                  disabled={cooldown > 0 || isLoading}
                  onClick={() => void handleResend()}
                  className="text-cyan-400 hover:text-cyan-300 disabled:text-slate-600"
                >
                  {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend Email'}
                </button>
              </div>
            </form>
          )}

          <p className="text-center text-xs text-slate-400">
            Already registered?{' '}
            <Link href="/login" className="text-cyan-400 hover:underline font-semibold">
              Sign in with Password, OTP, Google, GitHub or LinkedIn
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
