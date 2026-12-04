'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { GraduationCap, Building2, School, ArrowRight, ShieldCheck } from 'lucide-react';
import { useMockStore, UserRole } from '../../lib/mock-data/mockStore';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useRequestRoleUpgrade,
  useRoleUpgradeRequests,
  useUpdateUserProfile,
  useUserProfile,
} from '@/lib/queries/useOpportunityOs';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

export default function RoleSelectionPage() {
  const router = useRouter();
  const { user } = useAuth();
  const { setUserRole } = useMockStore();
  const { data: userProfile } = useUserProfile();
  const { data: roleRequests } = useRoleUpgradeRequests();
  const updateProfile = useUpdateUserProfile();
  const requestUpgrade = useRequestRoleUpgrade();

  const [savingRole, setSavingRole] = useState<UserRole | null>(null);
  const [verifyRole, setVerifyRole] = useState<'company' | 'university' | null>(null);
  const [organizationName, setOrganizationName] = useState('');
  const [workEmail, setWorkEmail] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [evidence, setEvidence] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSelect = async (role: UserRole) => {
    setErrorMsg(null);
    setStatusMsg(null);

    if (role === 'student') {
      setSavingRole(role);
      setUserRole('student');
      try {
        if (user) {
          await updateProfile.mutateAsync({ userRole: 'student' });
        }
        router.push('/overview');
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to switch role.');
        setSavingRole(null);
      }
      return;
    }

    if (role === 'admin') {
      setSavingRole(role);
      setUserRole('admin');
      router.push('/admin/verifications');
      return;
    }

    const alreadyVerified =
      role === 'company'
        ? Boolean(userProfile?.verifiedOrganizationId)
        : userProfile?.roleVerificationStatus === 'verified' && Boolean(userProfile?.verifiedUniversityName);

    if (alreadyVerified || !user) {
      setSavingRole(role);
      setUserRole(role);
      try {
        if (user) {
          await updateProfile.mutateAsync({ userRole: role });
        }
        if (role === 'company') {
          router.push(
            userProfile?.companyVerificationStatus === 'VERIFIED'
              ? '/company/dashboard'
              : '/company/verification'
          );
        } else if (role === 'university') {
          router.push('/university/dashboard');
        } else {
          router.push('/overview');
        }
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Failed to switch role.');
        setSavingRole(null);
      }
      return;
    }

    if (role === 'company') {
      setUserRole('company');
      router.push('/company/verification');
      return;
    }

    setVerifyRole(role);
  };

  const handleVerifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!verifyRole || !user) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await requestUpgrade.mutateAsync({
        requestedRole: verifyRole,
        organizationName: organizationName.trim(),
        workEmail: workEmail.trim(),
        verificationEvidence: evidence.trim() || undefined,
        inviteCode: inviteCode.trim() || undefined,
      });
      if (res.status === 'approved') {
        setUserRole(verifyRole);
        router.push(verifyRole === 'company' ? '/company/verification' : '/university/dashboard');
      } else {
        setStatusMsg(
          `Verification request recorded with status '${res.status}'. You retain Student access while your institutional domain is reviewed.`
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Verification request failed.');
    }
  };

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col justify-center items-center px-4 py-12 relative overflow-hidden">
      <div className="w-full max-w-3xl space-y-8 relative z-10 text-center">
        <div className="space-y-2">
          <Link href="/" className="inline-flex items-center gap-2">
            <span className="text-2xl font-black text-white">
              Nexte<span className="text-cyan-400">RaS</span>
            </span>
          </Link>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Select Your Ecosystem Role</h1>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            Student workspaces are instant; Company Recruiter and University Placement Portals require domain or invite verification.
          </p>
          {userProfile && (
            <div className="flex flex-wrap items-center justify-center gap-2">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-950/25 px-3.5 py-1 text-xs text-emerald-300">
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>
                  Active Role:{' '}
                  <strong className="capitalize">{userProfile.userRole ?? 'student'}</strong>
                  {userProfile.roleVerificationStatus ? ` (${userProfile.roleVerificationStatus})` : ''}
                  {userProfile.verifiedUniversityName ? ` • ${userProfile.verifiedUniversityName}` : ''}
                </span>
              </div>
              {userProfile.userRole === 'admin' && (
                <Link
                  href="/admin/verifications"
                  className="inline-flex items-center gap-1.5 rounded-full border border-violet-500/40 bg-violet-950/35 px-3.5 py-1 text-xs font-semibold text-violet-200 hover:bg-violet-900/40 transition"
                >
                  Open Admin Verification Desk
                  <ArrowRight className="h-3 w-3" />
                </Link>
              )}
            </div>
          )}
          {errorMsg && (
            <div className="mx-auto max-w-md rounded-lg border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}
          {statusMsg && (
            <div className="mx-auto max-w-md rounded-lg border border-emerald-500/40 bg-emerald-950/30 px-3 py-2 text-xs text-emerald-200">
              {statusMsg}
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-left">
          <button
            type="button"
            disabled={savingRole !== null}
            onClick={() => void handleSelect('student')}
            className="group cursor-pointer rounded-2xl border border-slate-800 bg-[#0D1322] p-6 hover:border-cyan-500/50 hover:bg-cyan-950/15 transition shadow-xl space-y-3 text-left disabled:opacity-60"
          >
            <div className="h-12 w-12 rounded-xl bg-cyan-950 border border-cyan-500/30 flex items-center justify-center text-cyan-400 group-hover:scale-105 transition">
              <GraduationCap className="h-6 w-6" />
            </div>
            <h2 className="text-base font-bold text-white group-hover:text-cyan-300 transition">Student</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Verify eligibility, build Career Passport, customize ATS resumes, and apply across real-world &amp; sandbox internships.
            </p>
            <div className="pt-2 flex items-center gap-1.5 text-xs text-cyan-400 font-semibold">
              <span>{savingRole === 'student' ? 'Switching...' : 'Enter Student Hub'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </button>

          <button
            type="button"
            disabled={savingRole !== null}
            onClick={() => void handleSelect('company')}
            className="group cursor-pointer rounded-2xl border border-slate-800 bg-[#0D1322] p-6 hover:border-blue-500/50 hover:bg-blue-950/15 transition shadow-xl space-y-3 text-left disabled:opacity-60"
          >
            <div className="h-12 w-12 rounded-xl bg-blue-950 border border-blue-500/30 flex items-center justify-center text-blue-400 group-hover:scale-105 transition">
              <Building2 className="h-6 w-6" />
            </div>
            <h2 className="text-base font-bold text-white group-hover:text-blue-300 transition">Company Recruiter</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Publish verified internships, review skill-verified Indian candidates, and manage AI-screened candidate pipelines.
            </p>
            <div className="pt-2 flex items-center gap-1.5 text-xs text-blue-400 font-semibold">
              <span>{savingRole === 'company' ? 'Switching...' : 'Verify / Enter Recruiter Hub'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </button>

          <button
            type="button"
            disabled={savingRole !== null}
            onClick={() => void handleSelect('university')}
            className="group cursor-pointer rounded-2xl border border-slate-800 bg-[#0D1322] p-6 hover:border-emerald-500/50 hover:bg-emerald-950/15 transition shadow-xl space-y-3 text-left disabled:opacity-60"
          >
            <div className="h-12 w-12 rounded-xl bg-emerald-950 border border-emerald-500/30 flex items-center justify-center text-emerald-400 group-hover:scale-105 transition">
              <School className="h-6 w-6" />
            </div>
            <h2 className="text-base font-bold text-white group-hover:text-emerald-300 transition">University / College</h2>
            <p className="text-xs text-slate-400 leading-relaxed">
              Track student placements, attest academic transcripts in the University Portal, and coordinate campus drives.
            </p>
            <div className="pt-2 flex items-center gap-1.5 text-xs text-emerald-400 font-semibold">
              <span>{savingRole === 'university' ? 'Switching...' : 'Verify / Enter Placement Hub'}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </div>
          </button>
        </div>

        {verifyRole && (
          <form
            onSubmit={handleVerifySubmit}
            className="rounded-2xl border border-blue-500/35 bg-[#0D1322] p-6 text-left space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <ShieldCheck className="h-4 w-4 text-cyan-400" />
                <span>
                  Verify {verifyRole === 'company' ? 'Corporate Recruiter' : 'University Placement Authority'} Access
                </span>
              </div>
              <button
                type="button"
                onClick={() => setVerifyRole(null)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Cancel
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                label={verifyRole === 'company' ? 'Company Name' : 'University / College Name'}
                value={organizationName}
                onChange={(e) => setOrganizationName(e.target.value)}
                placeholder={verifyRole === 'company' ? 'Acme Systems Pvt Ltd' : 'IIT Hyderabad / JNTUH'}
                required
              />
              <Input
                label={verifyRole === 'company' ? 'Corporate Email (non-free domain)' : 'Institutional Email (.ac.in / .edu.in)'}
                type="email"
                value={workEmail}
                onChange={(e) => setWorkEmail(e.target.value)}
                placeholder={verifyRole === 'company' ? 'hr@company.com' : 'tpo@university.ac.in'}
                required
              />
              <Input
                label="Verification Note / Official Designation"
                value={evidence}
                onChange={(e) => setEvidence(e.target.value)}
                placeholder="Placement Officer / Technical Recruiter"
              />
              <Input
                label="Invite Code (Optional)"
                value={inviteCode}
                onChange={(e) => setInviteCode(e.target.value)}
                placeholder="If provided by NexteRaS admin"
              />
            </div>
            <Button type="submit" variant="glow" size="md" isLoading={requestUpgrade.isPending}>
              Submit Verification &amp; Unlock Portal
            </Button>
          </form>
        )}

        {roleRequests && roleRequests.length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-5 text-left space-y-3">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Submitted Role Verification Requests
            </h2>
            <div className="space-y-2">
              {roleRequests.map((req) => (
                <div
                  key={req.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <span className="font-semibold text-white capitalize">{req.requestedRole}</span>
                    <span className="text-slate-400"> • {req.organizationName} ({req.workEmail})</span>
                  </div>
                  <span className="rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-cyan-300">
                    {req.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
