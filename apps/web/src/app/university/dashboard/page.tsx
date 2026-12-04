'use client';

import React from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import {
  School,
  Users,
  Award,
  ShieldCheck,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Lock,
  Sparkles,
} from 'lucide-react';
import { DashboardLayout } from '../../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { MetricCard } from '../../../components/ui/MetricCard';
import { useAuth } from '@/components/auth/AuthProvider';
import { QUERY_KEYS } from '@/lib/queries/useOpportunityOs';

export default function UniversityDashboardPage() {
  const { user, apiClient } = useAuth();
  const { data: overview, error } = useQuery({
    queryKey: QUERY_KEYS.universityOverview,
    queryFn: () => apiClient.getUniversityOverview(),
    enabled: Boolean(user),
    retry: false,
  });

  const institution = overview?.institution;
  const statusEntries = Object.entries(overview?.applicationStatusBreakdown ?? {});

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                {institution?.name ?? 'University Placement Cell'}
              </h1>
              <Badge variant="emerald">Institutional Portal</Badge>
              {institution?.domain && (
                <Badge variant="cyan">{institution.domain}</Badge>
              )}
              {institution?.isDemoMode && (
                <Badge variant="violet">Demo Governance View</Badge>
              )}
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              {institution?.city || institution?.state
                ? `${institution.city ?? ''}${institution.city && institution.state ? ', ' : ''}${institution.state ?? ''} • `
                : ''}
              Tenant-isolated placement monitoring, consent-gated student profiles, and academic attestation.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link href="/university/students">
              <Button variant="outline" size="sm">
                <Users className="h-4 w-4 mr-1.5 text-cyan-400" />
                <span>Students Roster</span>
              </Button>
            </Link>
            <Link href="/university/applications">
              <Button variant="outline" size="sm">
                <ClipboardList className="h-4 w-4 mr-1.5 text-blue-400" />
                <span>Application Activity</span>
              </Button>
            </Link>
            <Link href="/university/verification">
              <Button variant="glow" size="sm">
                <ShieldCheck className="h-4 w-4 mr-1.5 text-emerald-300" />
                <span>Verify Credentials</span>
              </Button>
            </Link>
          </div>
        </div>

        {institution?.disclaimer && (
          <div className="p-4 rounded-xl border border-violet-500/35 bg-violet-950/20 text-xs text-violet-100 flex items-start gap-3">
            <Lock className="h-4 w-4 text-violet-300 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <div className="font-semibold text-white">
                Demonstration of Proposed Integration (Not Officially Connected)
              </div>
              <p className="text-violet-200/90">{institution.disclaimer}</p>
              <p className="text-slate-300">
                Strict least-privilege isolation enforced: only students affiliated with{' '}
                <strong>{institution.shortName || institution.name}</strong> who explicitly enabled placement-cell sharing appear in roster and application feeds. Private resume files, emails, and phone numbers are never exposed.
              </p>
            </div>
          </div>
        )}

        {error && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200 flex items-center justify-between gap-3">
            <span>Switch workspace role to University (or use an authorized institutional account) to access tenant-isolated cohort metrics.</span>
            <Link href="/role-selection">
              <Button variant="outline" size="sm">Switch Workspace Role</Button>
            </Link>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricCard
            title="Consented Students"
            value={overview?.totalStudents ?? 0}
            subtitle={`${overview?.affiliatedPendingConsentCount ?? 0} affiliated pending consent`}
            icon={Users}
            color="emerald"
          />
          <MetricCard
            title="Verified Credentials"
            value={overview?.verifiedStudents ?? 0}
            subtitle="Institution attested"
            icon={Award}
            color="cyan"
          />
          <MetricCard
            title="Tracked Applications"
            value={overview?.activeApplications ?? 0}
            subtitle={`${overview?.submittedApplications ?? 0} submitted • ${overview?.acceptedApplications ?? 0} offers`}
            icon={Briefcase}
            color="sapphire"
          />
          <MetricCard
            title="Unique Internships"
            value={overview?.uniqueOpportunitiesApplied ?? 0}
            subtitle={`${overview?.recentAuditEventsCount ?? 0} audited portal reads`}
            icon={CheckCircle2}
            color="violet"
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <School className="h-4 w-4 text-emerald-400" />
                <span>Department Breakdown</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-slate-800 text-xs">
              {(overview?.departmentBreakdown ?? []).length === 0 ? (
                <p className="text-slate-400 py-4">No consented student records for this branch filter yet.</p>
              ) : (
                overview?.departmentBreakdown.map((d) => (
                  <div key={d.department} className="py-3 flex items-center justify-between">
                    <span className="font-bold text-white">{d.department}</span>
                    <span className="font-mono text-emerald-400 font-bold">{d.students} students</span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ClipboardList className="h-4 w-4 text-cyan-400" />
                <span>Application Status Pipeline</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-slate-800 text-xs">
              {statusEntries.length === 0 ? (
                <p className="text-slate-400 py-4">No consented application activity recorded yet.</p>
              ) : (
                statusEntries.map(([statusKey, count]) => (
                  <div key={statusKey} className="py-3 flex items-center justify-between">
                    <span className="font-semibold capitalize text-slate-200">
                      {statusKey.replace(/_/g, ' ')}
                    </span>
                    <Badge variant={statusKey === 'accepted' ? 'emerald' : statusKey === 'submitted' ? 'sapphire' : 'slate'}>
                      {count}
                    </Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Sparkles className="h-4 w-4 text-blue-400" />
                <span>Top Applied Employers</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-slate-800 text-xs">
              {(overview?.topAppliedCompanies ?? []).length === 0 ? (
                <p className="text-slate-400 py-4">No company application activity logged yet.</p>
              ) : (
                overview?.topAppliedCompanies.map((item) => (
                  <div key={item.organization} className="py-3 flex items-center justify-between">
                    <span className="font-bold text-white">{item.organization}</span>
                    <span className="font-mono text-cyan-400 font-bold">
                      {item.applications} apps
                    </span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        {(overview?.futureIntegrations?.length ?? 0) > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Planned Institutional Integrations</CardTitle>
              <CardDescription>
                Architecture hooks are prepared cleanly; external university &amp; DigiLocker connections are explicitly labeled as future integrations.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {overview?.futureIntegrations.map((item) => (
                <div
                  key={item.key}
                  className="p-3.5 rounded-xl border border-slate-800 bg-[#0B0F19] space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-white">{item.label}</span>
                    <Badge variant="violet">Future Integration</Badge>
                  </div>
                  <p className="text-slate-400">{item.description}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
}
