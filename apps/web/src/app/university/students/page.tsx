'use client';

import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Lock } from 'lucide-react';
import { DashboardLayout } from '../../../components/dashboard/DashboardLayout';
import { Card, CardContent } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Input } from '../../../components/ui/Input';
import { Select } from '../../../components/ui/Select';
import { useAuth } from '@/components/auth/AuthProvider';
import { QUERY_KEYS } from '@/lib/queries/useOpportunityOs';

export default function UniversityStudentsPage() {
  const { user, apiClient } = useAuth();
  const [searchQuery, setSearchQuery] = useState('');
  const [branchFilter, setBranchFilter] = useState('');
  const [gradYearFilter, setGradYearFilter] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);

  const { data: overview } = useQuery({
    queryKey: QUERY_KEYS.universityOverview,
    queryFn: () => apiClient.getUniversityOverview(),
    enabled: Boolean(user),
    retry: false,
  });

  const filterKey = `${searchQuery}|${branchFilter}|${gradYearFilter}|${verifiedOnly ? '1' : '0'}`;
  const { data: students, isLoading, error } = useQuery({
    queryKey: QUERY_KEYS.universityStudents(filterKey),
    queryFn: () =>
      apiClient.listUniversityStudents({
        q: searchQuery || undefined,
        branch: branchFilter || undefined,
        graduationYear: gradYearFilter ? Number(gradYearFilter) : undefined,
        verifiedOnly,
      }),
    enabled: Boolean(user),
    retry: false,
  });

  const rows = students ?? [];

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="pb-4 border-b border-slate-800">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
              {overview?.institution?.shortName
                ? `${overview.institution.shortName} Student Cohort Directory`
                : 'Student Cohort Directory'}
            </h1>
            <Badge variant="emerald">Consent-Gated Roster</Badge>
            {overview?.institution?.domain && (
              <Badge variant="cyan">{overview.institution.domain}</Badge>
            )}
          </div>
          <p className="text-xs sm:text-sm text-slate-400 mt-1">
            Institution-isolated student roster showing only affiliated students who explicitly opted in to placement cell visibility.
          </p>
        </div>

        <div className="p-3.5 rounded-xl border border-slate-800 bg-slate-950/60 text-xs text-slate-300 flex items-center gap-2.5">
          <Lock className="h-4 w-4 text-emerald-400 shrink-0" />
          <span>
            Least-privilege privacy filter active: phone numbers, personal email addresses, and raw resume PDFs are withheld from institutional feeds. Every read is recorded in the university audit log.
          </span>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-[#0B0F19] grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
          <Input
            label="Search Students"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Name, branch, or skill..."
          />
          <Input
            label="Branch Filter"
            value={branchFilter}
            onChange={(e) => setBranchFilter(e.target.value)}
            placeholder="e.g., CSE, ECE, IT"
          />
          <Select
            label="Graduation Batch"
            value={gradYearFilter}
            onChange={(e) => setGradYearFilter(e.target.value)}
            options={[
              { value: '', label: 'All Batches' },
              { value: '2025', label: '2025' },
              { value: '2026', label: '2026' },
              { value: '2027', label: '2027' },
              { value: '2028', label: '2028' },
              { value: '2029', label: '2029' },
            ]}
          />
          <label className="flex items-center gap-2 h-10 px-3 rounded-lg border border-slate-800 bg-slate-900/60 text-xs text-slate-200 cursor-pointer">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="rounded border-slate-700 bg-slate-900"
            />
            <span>Attested Students Only</span>
          </label>
        </div>

        {error && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200">
            Authorized university administrator access is required to view institution-isolated student records.
          </div>
        )}

        {isLoading ? (
          <div className="h-36 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : rows.length === 0 ? (
          <Card>
            <CardContent className="p-6 text-xs text-slate-400">
              No consented students match the active institution and filters. Students affiliated with your institution can grant sharing permission under Settings → University Placement Cell Consent.
            </CardContent>
          </Card>
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {rows.map((cand) => (
              <Card key={cand.studentProfileId}>
                <CardContent className="p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-white text-sm">{cand.fullName}</span>
                      <Badge variant={cand.isVerified ? 'emerald' : 'slate'}>
                        {cand.isVerified ? 'Academic Verified' : 'Pending Attestation'}
                      </Badge>
                      <Badge variant="cyan">
                        Consent: {cand.consentScope.replace(/_/g, ' ')}
                      </Badge>
                      {cand.cgpa != null && (
                        <span className="font-mono text-xs text-cyan-400 font-bold">{cand.cgpa} CGPA</span>
                      )}
                    </div>
                    <div className="text-xs text-slate-400">
                      {cand.degree} in {cand.branch} • {cand.collegeName} • Batch {cand.graduationYear} •{' '}
                      <span className="text-slate-200 font-medium">{cand.applicationsCount} applications</span>
                    </div>
                    {cand.skills.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {cand.skills.slice(0, 8).map((skill) => (
                          <span
                            key={skill}
                            className="px-2 py-0.5 rounded text-[10px] bg-slate-900 text-slate-300 border border-slate-800"
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
