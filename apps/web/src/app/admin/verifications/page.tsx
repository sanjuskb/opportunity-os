'use client';

import React, { useState } from 'react';
import {
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  ShieldCheck,
  ShieldX,
} from 'lucide-react';
import type { CompanyVerificationStatus } from '@opportunity-os/shared-types';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useAdminCompanyVerifications,
  useReviewAdminCompanyVerification,
  useUserProfile,
} from '@/lib/queries/useOpportunityOs';
import { VerificationStatusBadge } from '@/components/company/VerificationStatusBadge';

const STATUS_FILTERS: Array<{ value: string; label: string }> = [
  { value: '', label: 'All Verification Requests' },
  { value: 'PENDING_REVIEW', label: 'Pending Review' },
  { value: 'UNDER_REVIEW', label: 'Under Review' },
  { value: 'NEEDS_MORE_INFORMATION', label: 'Needs More Info' },
  { value: 'VERIFIED', label: 'Verified' },
  { value: 'REJECTED', label: 'Rejected' },
  { value: 'NOT_SUBMITTED', label: 'Not Submitted' },
];

export default function AdminVerificationsPage() {
  const { apiClient } = useAuth();
  const { data: userProfile } = useUserProfile();
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [notesByOrg, setNotesByOrg] = useState<Record<string, string>>({});
  const [rejectionByOrg, setRejectionByOrg] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const isVerifierAdmin = userProfile?.userRole === 'admin';
  const {
    data: organizations,
    isLoading,
    error,
  } = useAdminCompanyVerifications(statusFilter || undefined);
  const reviewMutation = useReviewAdminCompanyVerification();

  const handleDecision = async (
    orgId: string,
    decisionStatus: Exclude<CompanyVerificationStatus, 'NOT_SUBMITTED' | 'PENDING_REVIEW'>
  ) => {
    setFeedback(null);
    const reviewNotes = notesByOrg[orgId]?.trim() || undefined;
    const rejectionReason = rejectionByOrg[orgId]?.trim() || undefined;
    if (decisionStatus === 'REJECTED' && !rejectionReason && !reviewNotes) {
      setFeedback({
        type: 'error',
        text: 'Provide a clear reason or review note before rejecting an entity.',
      });
      return;
    }
    try {
      const updated = await reviewMutation.mutateAsync({
        organizationId: orgId,
        decisionStatus,
        reviewNotes,
        rejectionReason,
      });
      setFeedback({
        type: 'success',
        text: `Updated '${updated.companyName}' to ${updated.verificationStatus}.`,
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Verification decision failed.',
      });
    }
  };

  const handleOpenDoc = async (docId: string) => {
    setFeedback(null);
    try {
      const res = await apiClient.getCompanyVerificationDocDownloadUrl(docId);
      if (res.signedUrl) {
        window.open(res.signedUrl, '_blank', 'noopener,noreferrer');
      }
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to open document.',
      });
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-6xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                Company Verification Review Desk
              </h1>
              <Badge variant="violet">Authorized Admin RBAC</Badge>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Inspect Indian corporate identifiers (MCA21 CIN, GSTIN, Udyam), website domain signals, and supporting evidence before granting internship publishing rights.
            </p>
          </div>
          <div className="w-full sm:w-64">
            <Select
              label="Filter Status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              options={STATUS_FILTERS}
            />
          </div>
        </div>

        {!isVerifierAdmin && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200">
            Authorized verifier role (<code>admin</code>) is required on your Supabase-authenticated profile to review company verifications.
          </div>
        )}

        {error && isVerifierAdmin && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
            Unable to load verification queue ({error instanceof Error ? error.message : 'Forbidden'}).
          </div>
        )}

        {feedback && (
          <div
            className={`p-3.5 rounded-xl border text-xs ${
              feedback.type === 'success'
                ? 'border-emerald-500/40 bg-emerald-950/30 text-emerald-200'
                : 'border-rose-500/40 bg-rose-950/30 text-rose-200'
            }`}
          >
            {feedback.text}
          </div>
        )}

        {isLoading ? (
          <div className="h-44 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : (
          <div className="space-y-4">
            {(organizations ?? []).length === 0 ? (
              <Card>
                <CardContent className="p-8 text-center text-xs text-slate-400">
                  No organizations match this verification status filter.
                </CardContent>
              </Card>
            ) : (
              (organizations ?? []).map((org) => (
                <Card key={org.organizationId}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Building2 className="h-4 w-4 text-cyan-400" />
                          <CardTitle className="text-base">{org.companyName}</CardTitle>
                          <VerificationStatusBadge status={org.verificationStatus} />
                          {org.domainVerified && (
                            <Badge variant="emerald">Domain Verified ({org.officialDomain})</Badge>
                          )}
                        </div>
                        <CardDescription>
                          {org.companyType || 'Corporate Entity'} • {org.industry || 'General Industry'} • Website:{' '}
                          {org.websiteUrl || 'Not provided'}
                        </CardDescription>
                      </div>
                      <div className="text-xs text-slate-400 font-mono">
                        CIN: {org.cin || '—'} | GSTIN: {org.gstin || '—'} | Udyam: {org.udyamNumber || '—'}
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4 text-xs">
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 p-3.5 rounded-xl border border-slate-800 bg-[#0B0F19]">
                      <div>
                        <span className="text-slate-400">Authorized Representative:</span>{' '}
                        <span className="text-white font-medium">
                          {org.authorizedRepName || '—'} ({org.authorizedRepDesignation || '—'})
                        </span>
                        <div className="text-slate-400 mt-1">
                          Contact: {org.authorizedRepEmail || '—'} {org.authorizedRepPhone ? `• ${org.authorizedRepPhone}` : ''}
                        </div>
                      </div>
                      <div>
                        <span className="text-slate-400">Applicant Notes:</span>{' '}
                        <span className="text-slate-200">{org.verificationNotes || 'None provided'}</span>
                        {org.registeredAddress && (
                          <div className="text-slate-400 mt-1">Address: {org.registeredAddress}</div>
                        )}
                      </div>
                    </div>

                    {org.documents.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {org.documents.map((doc) => (
                          <Button
                            key={doc.id}
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => void handleOpenDoc(doc.id)}
                          >
                            <ExternalLink className="h-3 w-3 mr-1" />
                            <span>
                              {doc.documentType}: {doc.originalFilename}
                            </span>
                          </Button>
                        ))}
                      </div>
                    )}

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <input
                        type="text"
                        value={notesByOrg[org.organizationId] ?? ''}
                        onChange={(e) =>
                          setNotesByOrg((prev) => ({
                            ...prev,
                            [org.organizationId]: e.target.value,
                          }))
                        }
                        placeholder="Reviewer audit note (stored in verification audit log)..."
                        className="h-9 rounded-lg border border-slate-800 bg-[#0B0F19] px-3 text-xs text-slate-200"
                      />
                      <input
                        type="text"
                        value={rejectionByOrg[org.organizationId] ?? ''}
                        onChange={(e) =>
                          setRejectionByOrg((prev) => ({
                            ...prev,
                            [org.organizationId]: e.target.value,
                          }))
                        }
                        placeholder="Rejection / clarification reason (required if rejecting)..."
                        className="h-9 rounded-lg border border-slate-800 bg-[#0B0F19] px-3 text-xs text-slate-200"
                      />
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!isVerifierAdmin || reviewMutation.isPending}
                        onClick={() => void handleDecision(org.organizationId, 'UNDER_REVIEW')}
                      >
                        <Clock className="h-3.5 w-3.5 mr-1 text-blue-400" />
                        <span>Mark Under Review</span>
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!isVerifierAdmin || reviewMutation.isPending}
                        onClick={() => void handleDecision(org.organizationId, 'NEEDS_MORE_INFORMATION')}
                      >
                        <ShieldCheck className="h-3.5 w-3.5 mr-1 text-violet-400" />
                        <span>Needs More Info</span>
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!isVerifierAdmin || reviewMutation.isPending}
                        onClick={() => void handleDecision(org.organizationId, 'REJECTED')}
                      >
                        <ShieldX className="h-3.5 w-3.5 mr-1 text-rose-400" />
                        <span>Reject</span>
                      </Button>
                      <Button
                        type="button"
                        variant="glow"
                        size="sm"
                        disabled={!isVerifierAdmin || reviewMutation.isPending}
                        onClick={() => void handleDecision(org.organizationId, 'VERIFIED')}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5 mr-1 text-emerald-300" />
                        <span>Approve &amp; Verify</span>
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
