'use client';

import React from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { PlusCircle, Users, Briefcase, Sparkles, ShieldCheck, Lock } from 'lucide-react';
import { DashboardLayout } from '../../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardContent } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { MetricCard } from '../../../components/ui/MetricCard';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  QUERY_KEYS,
  useCompanyOpportunities,
  useCompanyVerification,
  useUserProfile,
} from '@/lib/queries/useOpportunityOs';
import {
  VerificationStatusBadge,
  getVerificationStatusMeta,
} from '@/components/company/VerificationStatusBadge';

export default function CompanyDashboardPage() {
  const { user, apiClient } = useAuth();
  const { data: userProfile } = useUserProfile();
  const { data: verification, error: verificationError } = useCompanyVerification();
  const { data: companyOpps } = useCompanyOpportunities();
  const { data: candidates, error: candError } = useQuery({
    queryKey: QUERY_KEYS.companyCandidates(),
    queryFn: () => apiClient.listCompanyCandidates(),
    enabled: Boolean(user && verification?.canPublishOpportunities),
    retry: false,
  });
  const { data: applicants } = useQuery({
    queryKey: QUERY_KEYS.companyApplicants,
    queryFn: () => apiClient.listCompanyApplicants(),
    enabled: Boolean(user),
    retry: false,
  });

  const opportunities = companyOpps ?? [];
  const verifiedCount = (candidates ?? []).filter((c) => c.isVerified).length;
  const requiresCompanyRole = Boolean(
    userProfile && (userProfile.userRole ?? 'student') !== 'company'
  );
  const canPublish = Boolean(verification?.canPublishOpportunities);
  const statusMeta = getVerificationStatusMeta(verification?.verificationStatus);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                {verification?.companyName
                  ? `${verification.companyName} — Recruiter Command Center`
                  : 'Recruiter Command Center'}
              </h1>
              <Badge variant="sapphire">Company Portal</Badge>
              {verification && <VerificationStatusBadge status={verification.verificationStatus} />}
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Manage entity verification, publish verified internships, and review skill-indexed candidates.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Link href="/company/verification">
              <Button variant="outline" size="sm">
                <ShieldCheck className="h-4 w-4 mr-1.5 text-cyan-400" />
                <span>Entity Verification</span>
              </Button>
            </Link>
            {canPublish ? (
              <Link href="/company/create">
                <Button variant="glow" size="sm">
                  <PlusCircle className="h-4 w-4 mr-1.5" />
                  <span>Post New Opportunity</span>
                </Button>
              </Link>
            ) : (
              <Link href="/company/verification">
                <Button variant="outline" size="sm">
                  <Lock className="h-4 w-4 mr-1.5 text-amber-400" />
                  <span>Verify Company to Publish</span>
                </Button>
              </Link>
            )}
          </div>
        </div>

        {(requiresCompanyRole || (candError && !verification)) && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200 flex items-center justify-between gap-3">
            <span>Recruiter portal endpoints require your workspace role to be set to Company and linked to a registered corporate entity.</span>
            <div className="flex items-center gap-2">
              <Link href="/company/verification">
                <Button variant="outline" size="sm">Register Company</Button>
              </Link>
              <Link href="/role-selection">
                <Button variant="outline" size="sm">Switch Workspace Role</Button>
              </Link>
            </div>
          </div>
        )}

        {(verification || verificationError) && !requiresCompanyRole && !canPublish && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="font-bold text-amber-200">
                Verification Gate Active ({verification?.verificationStatus ?? 'NOT_SUBMITTED'})
              </div>
              <p>{statusMeta.summary}</p>
            </div>
            <Link href="/company/verification" className="shrink-0">
              <Button variant="glow" size="sm">Complete Verification</Button>
            </Link>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricCard title="Company Postings" value={opportunities.length} subtitle="Tenant isolated" icon={Briefcase} color="sapphire" />
          <MetricCard title="Applicants" value={(applicants ?? []).length} subtitle="PostgreSQL tracked" icon={Users} color="cyan" />
          <MetricCard title="Talent Pool" value={(candidates ?? []).length} subtitle={canPublish ? 'Verified recruiter feed' : 'Unlocks after verification'} icon={Sparkles} color="violet" />
          <MetricCard title="Institution Verified" value={verifiedCount} subtitle="University accredited" icon={ShieldCheck} color="emerald" />
        </div>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Organization Postings</CardTitle>
            {canPublish ? (
              <Link href="/company/create" className="text-xs text-cyan-400 hover:underline">+ Create Role</Link>
            ) : (
              <Link href="/company/verification" className="text-xs text-amber-400 hover:underline">Verification required to post</Link>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            {opportunities.length === 0 ? (
              <p className="text-xs text-slate-400 py-4">
                {canPublish
                  ? 'No internships published under your organization yet. Create your first role to go live.'
                  : 'Internship publishing is disabled until your company passes verification.'}
              </p>
            ) : (
              opportunities.slice(0, 8).map((opp) => (
                <div key={opp.id} className="p-4 rounded-xl border border-slate-800 bg-[#0B0F19] flex items-center justify-between">
                  <div className="space-y-1">
                    <div className="font-bold text-white text-sm">{opp.title}</div>
                    <div className="text-xs text-slate-400">
                      {opp.organization} • {opp.location} {opp.stipendOrSalary ? `• ${opp.stipendOrSalary}` : ''}
                    </div>
                  </div>
                  <Link href={`/opportunities/${opp.id}`}>
                    <Button variant="outline" size="sm">View Details</Button>
                  </Link>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
}
