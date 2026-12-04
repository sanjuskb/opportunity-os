'use client';

import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Briefcase, Lock, ShieldCheck } from 'lucide-react';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { useAuth } from '@/components/auth/AuthProvider';
import { QUERY_KEYS } from '@/lib/queries/useOpportunityOs';

export default function UniversityApplicationsPage() {
  const { user, apiClient } = useAuth();
  const [q, setQ] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [branchFilter, setBranchFilter] = useState('');
  const [gradYear, setGradYear] = useState('');
  const [environment, setEnvironment] = useState('');

  const { data: overview } = useQuery({
    queryKey: QUERY_KEYS.universityOverview,
    queryFn: () => apiClient.getUniversityOverview(),
    enabled: Boolean(user),
    retry: false,
  });

  const filterParams = {
    q: q || undefined,
    status: statusFilter || undefined,
    branch: branchFilter || undefined,
    graduationYear: gradYear ? Number(gradYear) : undefined,
    environment: environment || undefined,
  };
  const {
    data: applications,
    isLoading,
    error,
  } = useQuery({
    queryKey: QUERY_KEYS.universityApplications(filterParams),
    queryFn: () => apiClient.listUniversityApplications(filterParams),
    enabled: Boolean(user),
    retry: false,
  });

  const { data: auditLogs } = useQuery({
    queryKey: QUERY_KEYS.universityAuditLogs,
    queryFn: () => apiClient.listUniversityAuditLogs(20),
    enabled: Boolean(user),
    retry: false,
  });

  const rows = applications ?? [];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="pb-4 border-b border-slate-800">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
              {overview?.institution?.shortName
                ? `${overview.institution.shortName} Student Application Monitoring`
                : 'Student Application Monitoring'}
            </h1>
            <Badge variant="sapphire">Consent-Scoped Feed</Badge>
            {overview?.institution?.domain && (
              <Badge variant="emerald">{overview.institution.domain}</Badge>
            )}
          </div>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Monitor which internships institution-linked students applied to and track application progression without exposing private documents.
          </p>
        </div>

        <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 text-xs text-slate-300 flex items-center gap-2.5">
          <Lock className="h-4 w-4 text-cyan-400 shrink-0" />
          <span>
            Only students who enabled <strong>academic_and_applications</strong> consent for{' '}
            <strong>{overview?.institution?.name ?? 'your institution'}</strong> are visible here. Private resume attachments, phone numbers, and emails are never returned.
          </span>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-[#0B0F19] grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <Input
            label="Search Student / Company"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Name, internship, company..."
          />
          <Select
            label="Application Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[
              { value: '', label: 'All Statuses' },
              { value: 'discovered', label: 'Discovered' },
              { value: 'saved', label: 'Saved' },
              { value: 'evaluating', label: 'Evaluating' },
              { value: 'eligible', label: 'Eligible' },
              { value: 'ready_for_review', label: 'Ready for Review' },
              { value: 'approved', label: 'Approved' },
              { value: 'submitted', label: 'Submitted' },
              { value: 'accepted', label: 'Accepted / Offer' },
              { value: 'rejected', label: 'Rejected' },
            ]}
          />
          <Input
            label="Branch"
            value={branchFilter}
            onChange={(e) => setBranchFilter(e.target.value)}
            placeholder="e.g., CSE, ECE"
          />
          <Select
            label="Graduation Batch"
            value={gradYear}
            onChange={(e) => setGradYear(e.target.value)}
            options={[
              { value: '', label: 'All Batches' },
              { value: '2025', label: '2025' },
              { value: '2026', label: '2026' },
              { value: '2027', label: '2027' },
              { value: '2028', label: '2028' },
              { value: '2029', label: '2029' },
            ]}
          />
          <Select
            label="Environment"
            value={environment}
            onChange={(e) => setEnvironment(e.target.value)}
            options={[
              { value: '', label: 'Real + Sandbox' },
              { value: 'real', label: 'Real-World Internships' },
              { value: 'sandbox', label: 'Simulation Sandbox' },
            ]}
          />
        </div>

        {error && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200">
            Authorized university administrator access is required to monitor institution application records.
          </div>
        )}

        {isLoading ? (
          <div className="h-40 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : rows.length === 0 ? (
          <Card>
            <CardContent className="p-6 text-xs text-slate-400">
              No consented student applications match these filters.
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-3">
            {rows.map((app) => (
              <Card key={app.applicationId}>
                <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Briefcase className="h-4 w-4 text-cyan-400" />
                      <span className="font-bold text-white text-sm">{app.opportunityTitle}</span>
                      <Badge variant={app.opportunityEnvironment === 'sandbox' ? 'violet' : 'slate'}>
                        {app.opportunityEnvironment}
                      </Badge>
                    </div>
                    <div className="text-xs text-slate-300">
                      Company: <strong>{app.organizationName}</strong> • Student:{' '}
                      <strong>{app.studentName}</strong> ({app.branch}, Batch {app.graduationYear}
                      {app.cgpa != null ? `, ${app.cgpa} CGPA` : ''})
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Badge
                      variant={
                        app.status === 'accepted'
                          ? 'emerald'
                          : app.status === 'submitted' || app.status === 'approved'
                          ? 'sapphire'
                          : app.status === 'rejected'
                          ? 'danger'
                          : 'amber'
                      }
                    >
                      {app.status.replace(/_/g, ' ')}
                    </Badge>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              <span>University Access Audit Trail</span>
            </CardTitle>
            <CardDescription>
              Immutable server-side audit log of sensitive institutional dashboard, roster, application, and attestation reads/writes.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(auditLogs ?? []).length === 0 ? (
              <p className="text-slate-400">No institutional access events logged yet.</p>
            ) : (
              auditLogs?.map((log) => (
                <div
                  key={log.id}
                  className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <span className="font-mono font-semibold text-cyan-300">{log.action}</span>
                    <span className="text-slate-400"> • {log.recordCount} record(s) accessed</span>
                  </div>
                  <span className="text-slate-500 font-mono text-[11px]">
                    {log.createdAt ? new Date(log.createdAt).toLocaleString() : '—'}
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardLayout>
  );
}
