'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Globe, Save, Check, Shield, User } from 'lucide-react';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { useMockStore } from '../../lib/mock-data/mockStore';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useCanonicalCareerPassport,
  usePatchCanonicalCareerPassport,
} from '@/lib/queries/useOpportunityOs';

export default function SettingsPage() {
  const { user, loading, signOut } = useAuth();
  const { activeLanguage, setActiveLanguage } = useMockStore();
  const { data: canonical } = useCanonicalCareerPassport();
  const patchCanonical = usePatchCanonicalCareerPassport();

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
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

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

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setErrorMsg(null);
    setSavedSuccess(false);
    try {
      await patchCanonical.mutateAsync({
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
        preferredLocations: preferredLocationsCsv
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setSavedSuccess(true);
      window.setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save preferences.');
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
                <Input label="Phone Number" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91 9876543210" />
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

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="glow"
              size="md"
              isLoading={patchCanonical.isPending}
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
