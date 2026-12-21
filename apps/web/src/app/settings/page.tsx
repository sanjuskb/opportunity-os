'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Bell, Globe, Save, Check, Shield, User, KeyRound, School } from 'lucide-react';
import type { NotificationFrequency } from '@opportunity-os/shared-types';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { useMockStore } from '../../lib/mock-data/mockStore';
import { useAuth } from '@/components/auth/AuthProvider';
import { createClient } from '@/lib/supabase/client';
import { getSupabasePublicConfig } from '@/lib/supabase/env';
import {
  formatAuthDeliveryError,
  MIN_PASSWORD_LENGTH,
  PASSWORD_REQUIREMENTS_HINT,
  validatePasswordUpdate,
} from '@/lib/auth/oauth';
import { hasAnalyticsConsent, setAnalyticsConsent } from '@/lib/observability/posthog';
import {
  useCanonicalCareerPassport,
  useMyUniversityConsent,
  usePatchCanonicalCareerPassport,
  useUpdateMyUniversityConsent,
  useUpdateUserPreferences,
  useUserPreferences,
} from '@/lib/queries/useOpportunityOs';

export default function SettingsPage() {
  const { user, loading, signOut } = useAuth();
  const { activeLanguage, setActiveLanguage } = useMockStore();
  const { data: canonical } = useCanonicalCareerPassport();
  const patchCanonical = usePatchCanonicalCareerPassport();
  const { data: userPrefs } = useUserPreferences();
  const updatePrefs = useUpdateUserPreferences();
  const { data: universityConsent } = useMyUniversityConsent();
  const updateUniversityConsent = useUpdateMyUniversityConsent();

  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [collegeName, setCollegeName] = useState('');
  const [degree, setDegree] = useState('B.Tech');
  const [branch, setBranch] = useState('Computer Science');
  const [graduationYear, setGraduationYear] = useState(2027);
  const [cgpa, setCgpa] = useState('8.5');
  const [careerGoals, setCareerGoals] = useState('');
  const [preferredLocationsCsv, setPreferredLocationsCsv] = useState('');
  const [notificationFrequency, setNotificationFrequency] = useState<NotificationFrequency>('daily');
  const [emailDigest, setEmailDigest] = useState(true);
  const [emailUrgent, setEmailUrgent] = useState(true);
  const [calendarInvites, setCalendarInvites] = useState(true);
  const [whatsappUrgent, setWhatsappUrgent] = useState(false);
  const [whatsappPhone, setWhatsappPhone] = useState('');
  const [timezone, setTimezone] = useState('Asia/Kolkata');
  const [quietHoursStart, setQuietHoursStart] = useState(22);
  const [quietHoursEnd, setQuietHoursEnd] = useState(7);
  const [unsubscribedAll, setUnsubscribedAll] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [analyticsEnabled, setAnalyticsEnabled] = useState<boolean>(true);
  const [isRecoveryFlow, setIsRecoveryFlow] = useState(false);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [updatingPassword, setUpdatingPassword] = useState(false);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [uniConsentGranted, setUniConsentGranted] = useState(false);
  const [uniConsentScope, setUniConsentScope] = useState<'none' | 'academic_only' | 'academic_and_applications'>('none');
  const [uniConsentMsg, setUniConsentMsg] = useState<string | null>(null);

  useEffect(() => {
    setAnalyticsEnabled(hasAnalyticsConsent());
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      if (params.get('recovery') === '1') {
        setIsRecoveryFlow(true);
      }
    }
    if (!getSupabasePublicConfig()) return;
    const supabase = createClient();
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event) => {
      if (event === 'PASSWORD_RECOVERY') {
        setIsRecoveryFlow(true);
      }
    });
    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!canonical) return;
    const sp = canonical.studentProfile;
    setFullName(canonical.fullName ?? '');
    if (canonical.preferredLanguage) {
      setActiveLanguage(canonical.preferredLanguage as typeof activeLanguage);
    }
    if (sp) {
      setPhone(sp.phone ?? '');
      setGithubUrl(sp.githubUrl ?? '');
      setLinkedinUrl(sp.linkedinUrl ?? '');
      setCollegeName(sp.collegeName ?? '');
      setDegree(sp.degree ?? 'B.Tech');
      setBranch(sp.branch ?? 'Computer Science');
      setGraduationYear(sp.graduationYear ?? 2027);
      setCgpa(sp.cgpa != null ? String(sp.cgpa) : '');
      setCareerGoals(sp.careerGoals ?? '');
      setPreferredLocationsCsv((sp.preferredLocations ?? []).join(', '));
    }
  }, [canonical, setActiveLanguage]);

  useEffect(() => {
    if (!userPrefs) return;
    setNotificationFrequency(userPrefs.notificationFrequency);
    setEmailDigest(userPrefs.emailDigest);
    setEmailUrgent(userPrefs.emailUrgent);
    setCalendarInvites(userPrefs.calendarInvites);
    setWhatsappUrgent(userPrefs.whatsappUrgent);
    setTimezone(userPrefs.timezone || 'Asia/Kolkata');
    setQuietHoursStart(userPrefs.quietHoursStart);
    setQuietHoursEnd(userPrefs.quietHoursEnd);
    setUnsubscribedAll(userPrefs.unsubscribedAll);
  }, [userPrefs]);

  useEffect(() => {
    if (!universityConsent) return;
    setUniConsentGranted(Boolean(universityConsent.consentGranted));
    setUniConsentScope(universityConsent.consentScope);
  }, [universityConsent]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setErrorMsg(null);
    setSavedSuccess(false);
    const locations = preferredLocationsCsv
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      await Promise.all([
        patchCanonical.mutateAsync({
          fullName: fullName.trim() || undefined,
          preferredLanguage: activeLanguage,
          phone: phone.trim() || null,
          githubUrl: githubUrl.trim() || null,
          linkedinUrl: linkedinUrl.trim() || null,
          collegeName: collegeName.trim() || undefined,
          degree: degree.trim() || undefined,
          branch: branch.trim() || undefined,
          graduationYear,
          cgpa: cgpa.trim() ? parseFloat(cgpa) : undefined,
          careerGoals: careerGoals.trim() || null,
          preferredLocations: locations,
        }),
        updatePrefs.mutateAsync({
          preferredLocations: locations,
          notificationFrequency,
          emailDigest,
          emailUrgent,
          calendarInvites,
          whatsappUrgent,
          ...(whatsappPhone.trim() ? { whatsappPhone: whatsappPhone.trim() } : {}),
          timezone: timezone.trim() || 'Asia/Kolkata',
          quietHoursStart: Math.min(23, Math.max(0, Number(quietHoursStart) || 0)),
          quietHoursEnd: Math.min(23, Math.max(0, Number(quietHoursEnd) || 0)),
          unsubscribedAll,
        }),
      ]);
      setSavedSuccess(true);
      window.setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save preferences.');
    }
  };

  const handlePasswordUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setPasswordError(null);
    setPasswordSuccess(null);

    const validationError = validatePasswordUpdate(newPassword, confirmPassword);
    if (validationError) {
      setPasswordError(validationError);
      return;
    }
    if (!getSupabasePublicConfig()) {
      setPasswordError('Supabase authentication configuration is unavailable.');
      return;
    }

    setUpdatingPassword(true);
    try {
      const supabase = createClient();
      const { error } = await supabase.auth.updateUser({ password: newPassword });
      if (error) {
        setPasswordError(formatAuthDeliveryError(error.message));
        return;
      }
      setNewPassword('');
      setConfirmPassword('');
      setIsRecoveryFlow(false);
      setPasswordSuccess('Password updated successfully. You can now sign in with your email and new password.');
    } catch (err) {
      setPasswordError(
        err instanceof Error ? formatAuthDeliveryError(err.message) : 'Unable to update password.'
      );
    } finally {
      setUpdatingPassword(false);
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-4xl">
        <div className="flex items-center justify-between pb-4 border-b border-slate-800">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Account &amp; Preferences</h1>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Updates here sync directly into your Canonical Career Passport, Resume Studio, Matching &amp; Voice AI.
            </p>
          </div>
          <Link href="/career-passport">
            <Button variant="outline" size="sm">Open Full Career Passport</Button>
          </Link>
        </div>

        {savedSuccess && (
          <div className="p-4 rounded-xl border border-emerald-500/40 bg-emerald-950/30 text-emerald-300 text-xs flex items-center gap-2">
            <Check className="h-4 w-4" />
            <span>Profile &amp; Canonical Career Passport synchronized to PostgreSQL successfully.</span>
          </div>
        )}

        {errorMsg && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-rose-200 text-xs">
            {errorMsg}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-emerald-400" />
              <span>Account Session (Supabase Auth)</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div>
              {loading ? (
                <p className="text-sm text-slate-300">Checking session...</p>
              ) : user ? (
                <p className="text-sm text-slate-200">
                  Signed in as <span className="font-medium text-cyan-300">{user.email}</span>
                </p>
              ) : (
                <p className="text-sm text-slate-400">Not signed in.</p>
              )}
            </div>

            {user ? (
              <button
                type="button"
                onClick={signOut}
                className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20 transition"
              >
                Sign Out
              </button>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center justify-center rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 transition"
              >
                Sign In
              </Link>
            )}
          </CardContent>
        </Card>

        <Card id="password-security">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-cyan-400" />
              <span>Account Security &amp; Password</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {isRecoveryFlow && (
              <div
                role="status"
                className="rounded-lg border border-cyan-500/40 bg-cyan-950/30 p-3 text-xs text-cyan-200"
              >
                Password recovery verified — choose and confirm your new password below to finish resetting your account.
              </div>
            )}

            {passwordSuccess && (
              <div
                role="status"
                className="rounded-lg border border-emerald-500/40 bg-emerald-950/30 p-3 text-xs text-emerald-300 flex items-center gap-2"
              >
                <Check className="h-4 w-4 shrink-0" />
                <span>{passwordSuccess}</span>
              </div>
            )}

            {passwordError && (
              <div
                role="alert"
                className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-3 text-xs text-rose-200"
              >
                {passwordError}
              </div>
            )}

            <p className="text-xs text-slate-400">
              Set or update your sign-in password after email recovery or OAuth sign-in. {PASSWORD_REQUIREMENTS_HINT}
            </p>

            <form onSubmit={handlePasswordUpdate} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="New Password"
                  type="password"
                  autoComplete="new-password"
                  minLength={MIN_PASSWORD_LENGTH}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  disabled={!user}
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
                  disabled={!user}
                  placeholder="Re-enter new password"
                />
              </div>

              <div className="flex justify-end">
                <Button
                  type="submit"
                  variant="secondary"
                  size="sm"
                  isLoading={updatingPassword}
                  disabled={!user}
                >
                  <KeyRound className="h-3.5 w-3.5 mr-1.5" />
                  <span>Update Password</span>
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <form onSubmit={handleSave} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <User className="h-4 w-4 text-cyan-400" />
                <span>Personal, Contact &amp; Academic Information</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input label="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
                <Input label="Phone Number" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 90000 00000" />
                <Input label="GitHub URL" value={githubUrl} onChange={(e) => setGithubUrl(e.target.value)} placeholder="https://github.com/..." />
                <Input label="LinkedIn URL" value={linkedinUrl} onChange={(e) => setLinkedinUrl(e.target.value)} placeholder="https://linkedin.com/in/..." />
                <Input label="College / University" value={collegeName} onChange={(e) => setCollegeName(e.target.value)} />
                <Input label="Preferred Locations" value={preferredLocationsCsv} onChange={(e) => setPreferredLocationsCsv(e.target.value)} placeholder="Bengaluru, Hyderabad, Remote" />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <Input label="Degree" value={degree} onChange={(e) => setDegree(e.target.value)} />
                <Input label="Branch / Major" value={branch} onChange={(e) => setBranch(e.target.value)} />
                <Input
                  label="Batch Year"
                  type="number"
                  value={String(graduationYear)}
                  onChange={(e) => setGraduationYear(Number(e.target.value) || 2027)}
                />
                <Input label="Verified CGPA" value={cgpa} onChange={(e) => setCgpa(e.target.value)} />
              </div>

              <Input
                label="Career Goals"
                value={careerGoals}
                onChange={(e) => setCareerGoals(e.target.value)}
                placeholder="Describe target internship / full-time roles"
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Globe className="h-4 w-4 text-violet-400" />
                <span>Language &amp; Voice Preferences</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Select
                label="Operating & Voice AI Language"
                value={activeLanguage}
                onChange={(e) => setActiveLanguage(e.target.value as typeof activeLanguage)}
                options={APP_CONFIG.SUPPORTED_LANGUAGES.map((l) => ({
                  value: l.code,
                  label: `${l.name} (${l.native})`,
                }))}
              />
              <p className="text-xs text-slate-400">
                All voice assistant answers and mock interview feedback adapt across all 9 supported Indian languages.
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-amber-400" />
                <span>Notification Consent, Channels &amp; Quiet Hours (DPDP)</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <Select
                  label="Alert Cadence"
                  value={notificationFrequency}
                  onChange={(e) => setNotificationFrequency(e.target.value as NotificationFrequency)}
                  options={[
                    { value: 'instant', label: 'Instant High-Match Alerts' },
                    { value: 'daily', label: 'Daily Consolidated Digest' },
                    { value: 'weekly', label: 'Weekly Summary' },
                    { value: 'none', label: 'Paused (No Alerts)' },
                  ]}
                />
                <Select
                  label="Timezone"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  options={[
                    { value: 'Asia/Kolkata', label: 'Asia/Kolkata (IST)' },
                    { value: 'UTC', label: 'UTC' },
                    { value: 'America/New_York', label: 'America/New_York' },
                    { value: 'Europe/London', label: 'Europe/London' },
                  ]}
                />
                <Input
                  label="Quiet Hours Start (0–23h)"
                  type="number"
                  min={0}
                  max={23}
                  value={String(quietHoursStart)}
                  onChange={(e) => setQuietHoursStart(Math.min(23, Math.max(0, Number(e.target.value) || 0)))}
                />
                <Input
                  label="Quiet Hours End (0–23h)"
                  type="number"
                  min={0}
                  max={23}
                  value={String(quietHoursEnd)}
                  onChange={(e) => setQuietHoursEnd(Math.min(23, Math.max(0, Number(e.target.value) || 0)))}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                <button
                  type="button"
                  role="switch"
                  aria-checked={emailDigest}
                  onClick={() => setEmailDigest((v) => !v)}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 text-left text-xs transition ${
                    emailDigest
                      ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200'
                      : 'border-slate-800 bg-slate-900/70 text-slate-400'
                  }`}
                >
                  <div>
                    <p className="font-semibold">Email Career Digest</p>
                    <p className="text-[11px] opacity-80">Curated eligible matches &amp; onboarding guidance</p>
                  </div>
                  <span className="font-bold">{emailDigest ? 'ON' : 'OFF'}</span>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={emailUrgent}
                  onClick={() => setEmailUrgent((v) => !v)}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 text-left text-xs transition ${
                    emailUrgent
                      ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-200'
                      : 'border-slate-800 bg-slate-900/70 text-slate-400'
                  }`}
                >
                  <div>
                    <p className="font-semibold">Urgent Deadline &amp; Approval Alerts</p>
                    <p className="text-[11px] opacity-80">48h/12h deadlines, interviews &amp; M11 review requests</p>
                  </div>
                  <span className="font-bold">{emailUrgent ? 'ON' : 'OFF'}</span>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={calendarInvites}
                  onClick={() => setCalendarInvites((v) => !v)}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 text-left text-xs transition ${
                    calendarInvites
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200'
                      : 'border-slate-800 bg-slate-900/70 text-slate-400'
                  }`}
                >
                  <div>
                    <p className="font-semibold">Calendar Reminders (.ics)</p>
                    <p className="text-[11px] opacity-80">Attach RFC 5545 calendar invites to deadline alerts</p>
                  </div>
                  <span className="font-bold">{calendarInvites ? 'ON' : 'OFF'}</span>
                </button>

                <button
                  type="button"
                  role="switch"
                  aria-checked={whatsappUrgent}
                  onClick={() => setWhatsappUrgent((v) => !v)}
                  className={`flex items-center justify-between rounded-xl border px-4 py-3 text-left text-xs transition ${
                    whatsappUrgent
                      ? 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                      : 'border-slate-800 bg-slate-900/70 text-slate-400'
                  }`}
                >
                  <div>
                    <p className="font-semibold">
                      WhatsApp Urgent Opt-In ({userPrefs?.whatsappVerified ? 'Verified' : 'Unverified'})
                    </p>
                    <p className="text-[11px] opacity-80">Explicit opt-in only for time-critical deadlines</p>
                  </div>
                  <span className="font-bold">{whatsappUrgent ? 'ON' : 'OFF'}</span>
                </button>
              </div>

              {whatsappUrgent && (
                <Input
                  label="WhatsApp Number (optional update; re-triggers verification)"
                  value={whatsappPhone}
                  onChange={(e) => setWhatsappPhone(e.target.value)}
                  placeholder="+91 90000 00000"
                />
              )}

              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pt-2 border-t border-slate-800">
                <div>
                  <p className="text-xs font-medium text-slate-200">Pause All Automation Notifications</p>
                  <p className="text-[11px] text-slate-400">
                    Withdraws consent for digest and reminder workflows immediately (you remain signed up for manual dashboard access).
                  </p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={unsubscribedAll}
                  onClick={() => setUnsubscribedAll((v) => !v)}
                  className={`shrink-0 rounded-lg border px-4 py-2 text-xs font-semibold transition ${
                    unsubscribedAll
                      ? 'border-rose-500/40 bg-rose-500/15 text-rose-300'
                      : 'border-slate-700 bg-slate-900 text-slate-300'
                  }`}
                >
                  {unsubscribedAll ? 'All Alerts Paused' : 'Receiving Consented Alerts'}
                </button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-emerald-400" />
                <span>Observability &amp; Privacy Consent</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="space-y-1">
                <p className="text-sm font-medium text-slate-200">Anonymous Product Analytics (PostHog)</p>
                <p className="text-xs text-slate-400">
                  Tracks feature usage using pseudonymous IDs only. Resumes, transcripts, passwords, OTPs, and personal contact data are never transmitted.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={analyticsEnabled}
                onClick={() => {
                  const next = !analyticsEnabled;
                  setAnalyticsEnabled(next);
                  setAnalyticsConsent(next);
                }}
                className={`shrink-0 rounded-lg border px-4 py-2 text-xs font-semibold transition ${
                  analyticsEnabled
                    ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                    : 'border-slate-700 bg-slate-900 text-slate-400'
                }`}
              >
                {analyticsEnabled ? 'Analytics Enabled' : 'Analytics Opted Out'}
              </button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <School className="h-4 w-4 text-emerald-400" />
                <span>University Placement Cell Consent</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="text-xs text-slate-400 space-y-1">
                <p>
                  Affiliated Institution:{' '}
                  <strong className="text-white">
                    {universityConsent?.institutionName ??
                      (collegeName.trim() || 'Not yet matched to a registered portal')}
                  </strong>
                  {universityConsent?.institutionDomain ? ` (${universityConsent.institutionDomain})` : ''}
                </p>
                <p>
                  Granting consent permits verified university placement administrators at your affiliated institution to view only your non-private academic profile and, if selected, anonymized internship application progression. Personal email, phone numbers, and private resumes remain hidden.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
                <Select
                  label="Sharing Scope"
                  value={uniConsentGranted ? (uniConsentScope === 'none' ? 'academic_and_applications' : uniConsentScope) : 'none'}
                  onChange={(e) => {
                    const val = e.target.value as 'none' | 'academic_only' | 'academic_and_applications';
                    setUniConsentScope(val);
                    setUniConsentGranted(val !== 'none');
                  }}
                  options={[
                    { value: 'none', label: 'Revoked / Private (Do not share)' },
                    { value: 'academic_only', label: 'Academic Profile Only (CGPA, branch, skills)' },
                    { value: 'academic_and_applications', label: 'Academic Profile + Internship Applications' },
                  ]}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  isLoading={updateUniversityConsent.isPending}
                  onClick={async () => {
                    setUniConsentMsg(null);
                    try {
                      const updated = await updateUniversityConsent.mutateAsync({
                        consentGranted: uniConsentGranted && uniConsentScope !== 'none',
                        consentScope: uniConsentGranted ? uniConsentScope : 'none',
                        collegeName: collegeName.trim() || undefined,
                      });
                      setUniConsentMsg(
                        updated.consentGranted
                          ? `Consent updated (${updated.consentScope.replace(/_/g, ' ')}) for ${updated.institutionName ?? 'your institution'}.`
                          : 'Institutional placement sharing revoked.'
                      );
                    } catch (err) {
                      setUniConsentMsg(
                        err instanceof Error ? err.message : 'Unable to update university consent.'
                      );
                    }
                  }}
                >
                  Update University Consent
                </Button>
              </div>
              {uniConsentMsg && (
                <p className="text-xs text-cyan-300">{uniConsentMsg}</p>
              )}
            </CardContent>
          </Card>

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="glow"
              size="md"
              isLoading={patchCanonical.isPending || updatePrefs.isPending}
              disabled={!user}
            >
              <Save className="h-4 w-4 mr-1.5" />
              <span>Save Changes</span>
            </Button>
          </div>
        </form>
      </div>
    </DashboardLayout>
  );
}
