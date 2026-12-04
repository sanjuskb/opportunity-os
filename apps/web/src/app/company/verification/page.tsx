'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileCheck2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Upload,
} from 'lucide-react';
import type {
  CompanyVerificationDocType,
  FutureIntegrationNotice,
} from '@opportunity-os/shared-types';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useCompanyVerification,
  useRegisterCompanyWorkspace,
  useSubmitCompanyVerification,
  useUploadCompanyVerificationDoc,
  useUserProfile,
} from '@/lib/queries/useOpportunityOs';
import {
  VerificationStatusBadge,
  getVerificationStatusMeta,
} from '@/components/company/VerificationStatusBadge';

const DOC_TYPE_OPTIONS: Array<{ value: CompanyVerificationDocType; label: string }> = [
  { value: 'COI_MCA21', label: 'Certificate of Incorporation / MCA21 Master Data' },
  { value: 'GST_CERTIFICATE', label: 'GST Registration Certificate (GSTIN)' },
  { value: 'UDYAM_CERTIFICATE', label: 'MSME Udyam Registration Certificate' },
  { value: 'DOMAIN_PROOF', label: 'Official Website / Domain Ownership Proof' },
  { value: 'AUTHORIZED_REP_ID', label: 'Authorized Representative Employment / Authorization Proof' },
  { value: 'OTHER', label: 'Other Supporting Corporate Record' },
];

const FALLBACK_FUTURE_INTEGRATIONS: FutureIntegrationNotice[] = [
  {
    key: 'mca21_registry',
    label: 'MCA21 Corporate Registry API Integration',
    status: 'PLANNED_FUTURE_INTEGRATION',
    description: 'Planned automated lookup of CIN, company status, and directors via MCA21/API Setu.',
  },
  {
    key: 'gstn_verification',
    label: 'GSTIN / GSTN Verification Integration',
    status: 'PLANNED_FUTURE_INTEGRATION',
    description: 'Planned automated GSTIN active-taxpayer and legal trade name verification.',
  },
  {
    key: 'udyam_verification',
    label: 'MSME Udyam Verification Integration',
    status: 'PLANNED_FUTURE_INTEGRATION',
    description: 'Planned automated MSME Udyam registration certificate check for startups and SMEs.',
  },
  {
    key: 'authorized_rep_kyc',
    label: 'Authorized Company Representative Verification',
    status: 'PLANNED_FUTURE_INTEGRATION',
    description: 'Planned corporate email DKIM/SPF sign-off and authorized signatory verification.',
  },
  {
    key: 'company_trust_scoring',
    label: 'Automated Company Trust Scoring',
    status: 'PLANNED_FUTURE_INTEGRATION',
    description: 'Planned continuous trust & anti-fraud scoring across historical internship fulfillments.',
  },
];

export default function CompanyVerificationPage() {
  const { user, apiClient } = useAuth();
  const { data: userProfile } = useUserProfile();
  const {
    data: verification,
    isLoading,
    error: verificationError,
  } = useCompanyVerification();
  const registerWorkspace = useRegisterCompanyWorkspace();
  const submitVerification = useSubmitCompanyVerification();
  const uploadDoc = useUploadCompanyVerificationDoc();

  const [companyName, setCompanyName] = useState('');
  const [industry, setIndustry] = useState('');
  const [headcountRange, setHeadcountRange] = useState('11-50');
  const [companyType, setCompanyType] = useState('Private Limited');
  const [registeredAddress, setRegisteredAddress] = useState('');
  const [description, setDescription] = useState('');
  const [cin, setCin] = useState('');
  const [gstin, setGstin] = useState('');
  const [udyamNumber, setUdyamNumber] = useState('');
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [authorizedRepName, setAuthorizedRepName] = useState('');
  const [authorizedRepDesignation, setAuthorizedRepDesignation] = useState('');
  const [authorizedRepEmail, setAuthorizedRepEmail] = useState('');
  const [authorizedRepPhone, setAuthorizedRepPhone] = useState('');
  const [verificationNotes, setVerificationNotes] = useState('');

  const [docType, setDocType] = useState<CompanyVerificationDocType>('COI_MCA21');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  useEffect(() => {
    if (!verification) return;
    setCompanyName(verification.companyName ?? '');
    setIndustry(verification.industry ?? '');
    setHeadcountRange(verification.headcountRange ?? '11-50');
    setCompanyType(verification.companyType ?? 'Private Limited');
    setRegisteredAddress(verification.registeredAddress ?? '');
    setDescription(verification.description ?? '');
    setCin(verification.cin ?? '');
    setGstin(verification.gstin ?? '');
    setUdyamNumber(verification.udyamNumber ?? '');
    setWebsiteUrl(verification.websiteUrl ?? '');
    setAuthorizedRepName(verification.authorizedRepName ?? '');
    setAuthorizedRepDesignation(verification.authorizedRepDesignation ?? '');
    setAuthorizedRepEmail(verification.authorizedRepEmail ?? user?.email ?? '');
    setAuthorizedRepPhone(verification.authorizedRepPhone ?? '');
    setVerificationNotes(verification.verificationNotes ?? '');
  }, [verification, user?.email]);

  useEffect(() => {
    if (!verification && user?.email && !authorizedRepEmail) {
      setAuthorizedRepEmail(user.email);
    }
  }, [verification, user?.email, authorizedRepEmail]);

  const needsCompanyWorkspace =
    !verification &&
    (userProfile?.userRole !== 'company' || Boolean(verificationError));

  const statusMeta = getVerificationStatusMeta(verification?.verificationStatus);
  const futureList = verification?.futureIntegrations?.length
    ? verification.futureIntegrations
    : FALLBACK_FUTURE_INTEGRATIONS;

  const handleRegisterWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);
    if (!companyName.trim()) {
      setFeedback({ type: 'error', text: 'Please enter the legal company name.' });
      return;
    }
    try {
      await registerWorkspace.mutateAsync({
        companyName: companyName.trim(),
        industry: industry.trim() || undefined,
        companyType,
        websiteUrl: websiteUrl.trim() || undefined,
        authorizedRepName: authorizedRepName.trim() || undefined,
        authorizedRepDesignation: authorizedRepDesignation.trim() || undefined,
        authorizedRepEmail: authorizedRepEmail.trim() || undefined,
      });
      setFeedback({
        type: 'success',
        text: 'Company workspace created in NOT_SUBMITTED status. Add registration identifiers and submit for verification.',
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to register company workspace.',
      });
    }
  };

  const handleSaveVerification = async (submitForReview: boolean) => {
    setFeedback(null);
    try {
      const updated = await submitVerification.mutateAsync({
        companyName: companyName.trim() || undefined,
        industry: industry.trim() || undefined,
        headcountRange: headcountRange.trim() || undefined,
        companyType: companyType.trim() || undefined,
        description: description.trim() || undefined,
        registeredAddress: registeredAddress.trim() || undefined,
        cin: cin.trim() || undefined,
        gstin: gstin.trim() || undefined,
        udyamNumber: udyamNumber.trim() || undefined,
        websiteUrl: websiteUrl.trim() || undefined,
        authorizedRepName: authorizedRepName.trim() || undefined,
        authorizedRepDesignation: authorizedRepDesignation.trim() || undefined,
        authorizedRepEmail: authorizedRepEmail.trim() || undefined,
        authorizedRepPhone: authorizedRepPhone.trim() || undefined,
        verificationNotes: verificationNotes.trim() || undefined,
        submitForReview,
      });
      setFeedback({
        type: 'success',
        text: submitForReview
          ? `Verification dossier submitted. Current status: ${updated.verificationStatus}. Publishing internships will unlock once an authorized verifier marks your entity VERIFIED.`
          : 'Company verification draft saved cleanly.',
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save verification details.',
      });
    }
  };

  const handleUploadDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) return;
    setFeedback(null);
    try {
      const uploaded = await uploadDoc.mutateAsync({
        file: selectedFile,
        documentType: docType,
      });
      setSelectedFile(null);
      setFeedback({
        type: 'success',
        text: `Uploaded '${uploaded.originalFilename}' (${uploaded.documentType}) securely to private document storage.`,
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Document upload failed.',
      });
    }
  };

  const handleOpenDocument = async (docId: string) => {
    setFeedback(null);
    try {
      const res = await apiClient.getCompanyVerificationDocDownloadUrl(docId);
      if (res.signedUrl) {
        window.open(res.signedUrl, '_blank', 'noopener,noreferrer');
      } else {
        setFeedback({ type: 'error', text: 'Document preview URL is unavailable.' });
      }
    } catch (err) {
      setFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to generate document URL.',
      });
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 max-w-5xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                Company Entity Verification
              </h1>
              <VerificationStatusBadge status={verification?.verificationStatus} />
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Verify your legal business identity before publishing internships on NexteRaS.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/company/dashboard">
              <Button variant="outline" size="sm">Back to Command Center</Button>
            </Link>
            {verification?.canPublishOpportunities && (
              <Link href="/company/create">
                <Button variant="glow" size="sm">Publish Internship</Button>
              </Link>
            )}
          </div>
        </div>

        <div
          className={`p-4 rounded-xl border text-xs leading-relaxed flex items-start gap-3 ${
            verification?.verificationStatus === 'VERIFIED'
              ? 'border-emerald-500/40 bg-emerald-950/25 text-emerald-200'
              : verification?.verificationStatus === 'REJECTED'
              ? 'border-rose-500/40 bg-rose-950/25 text-rose-200'
              : 'border-amber-500/40 bg-amber-950/25 text-amber-100'
          }`}
        >
          {verification?.verificationStatus === 'VERIFIED' ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
          ) : verification?.verificationStatus === 'REJECTED' ? (
            <ShieldAlert className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
          ) : (
            <Clock className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
          )}
          <div className="space-y-1">
            <div className="font-semibold">
              Verification Status: {verification?.verificationStatus ?? 'NOT_SUBMITTED'}
            </div>
            <p>{statusMeta.summary}</p>
            {verification?.verificationReviewNotes && (
              <p className="pt-1 text-slate-200">
                <strong>Reviewer Note:</strong> {verification.verificationReviewNotes}
              </p>
            )}
            {verification?.rejectionReason && (
              <p className="text-rose-300">
                <strong>Rejection Reason:</strong> {verification.rejectionReason}
              </p>
            )}
          </div>
        </div>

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
        ) : needsCompanyWorkspace ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="h-4 w-4 text-blue-400" />
                <span>Register Company Recruiter Workspace</span>
              </CardTitle>
              <CardDescription>
                Create your isolated corporate tenant record in NOT_SUBMITTED state, then complete corporate registration and submit for review.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleRegisterWorkspace} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Legal Company Name"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    placeholder="e.g., NexteRaS Demo Technologies Pvt Ltd"
                    required
                  />
                  <Input
                    label="Industry"
                    value={industry}
                    onChange={(e) => setIndustry(e.target.value)}
                    placeholder="Software & AI Infrastructure"
                  />
                  <Select
                    label="Entity Type"
                    value={companyType}
                    onChange={(e) => setCompanyType(e.target.value)}
                    options={[
                      { value: 'Private Limited', label: 'Private Limited Company' },
                      { value: 'Public Limited', label: 'Public Limited Company' },
                      { value: 'LLP', label: 'Limited Liability Partnership (LLP)' },
                      { value: 'MSME / Proprietorship', label: 'MSME / Sole Proprietorship' },
                      { value: 'Section 8 / Non-Profit', label: 'Section 8 / Research Organization' },
                    ]}
                  />
                  <Input
                    label="Official Website URL"
                    value={websiteUrl}
                    onChange={(e) => setWebsiteUrl(e.target.value)}
                    placeholder="https://company.example.in"
                  />
                  <Input
                    label="Authorized Representative Name"
                    value={authorizedRepName}
                    onChange={(e) => setAuthorizedRepName(e.target.value)}
                    placeholder="Full name of HR / Director"
                  />
                  <Input
                    label="Authorized Representative Email"
                    type="email"
                    value={authorizedRepEmail}
                    onChange={(e) => setAuthorizedRepEmail(e.target.value)}
                    placeholder="hr@company.example.in"
                  />
                </div>
                <Button
                  type="submit"
                  variant="glow"
                  size="md"
                  isLoading={registerWorkspace.isPending}
                >
                  Create Company Workspace
                </Button>
              </form>
            </CardContent>
          </Card>
        ) : (
          <>
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 text-cyan-400" />
                    <span>Indian Corporate &amp; Authorized Representative Dossier</span>
                  </CardTitle>
                  <div className="flex items-center gap-2">
                    <Badge variant={verification?.domainVerified ? 'emerald' : 'slate'}>
                      {verification?.domainVerified
                        ? `Domain Matched (${verification.officialDomain})`
                        : 'Domain Match Pending'}
                    </Badge>
                    {!verification?.canPublishOpportunities && (
                      <Badge variant="amber">
                        <Lock className="h-3 w-3" /> Publishing Locked
                      </Badge>
                    )}
                  </div>
                </div>
                <CardDescription>
                  Provide at least one Indian statutory registration identifier (MCA21 CIN, GSTIN, or MSME Udyam) or official corporate website along with authorized representative details.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Registered Entity Name"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                    required
                  />
                  <Input
                    label="Industry / Sector"
                    value={industry}
                    onChange={(e) => setIndustry(e.target.value)}
                    placeholder="DeepTech / FinTech / SaaS"
                  />
                  <Select
                    label="Legal Entity Structure"
                    value={companyType}
                    onChange={(e) => setCompanyType(e.target.value)}
                    options={[
                      { value: 'Private Limited', label: 'Private Limited Company (CIN)' },
                      { value: 'Public Limited', label: 'Public Limited Company (CIN)' },
                      { value: 'LLP', label: 'Limited Liability Partnership (LLP)' },
                      { value: 'MSME / Proprietorship', label: 'MSME / Sole Proprietorship (Udyam)' },
                      { value: 'Section 8 / Non-Profit', label: 'Section 8 / Non-Profit' },
                    ]}
                  />
                  <Input
                    label="Headcount Range"
                    value={headcountRange}
                    onChange={(e) => setHeadcountRange(e.target.value)}
                    placeholder="11-50 / 51-200 / 201-500"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-800/80">
                  <Input
                    label="MCA21 CIN (if applicable)"
                    value={cin}
                    onChange={(e) => setCin(e.target.value.toUpperCase())}
                    placeholder="U72900KA2024PTC123456"
                  />
                  <Input
                    label="GSTIN (if applicable)"
                    value={gstin}
                    onChange={(e) => setGstin(e.target.value.toUpperCase())}
                    placeholder="36AAFCN1234K1Z5"
                  />
                  <Input
                    label="MSME Udyam Number (if applicable)"
                    value={udyamNumber}
                    onChange={(e) => setUdyamNumber(e.target.value.toUpperCase())}
                    placeholder="UDYAM-TS-02-0012345"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-800/80">
                  <Input
                    label="Official Company Website"
                    value={websiteUrl}
                    onChange={(e) => setWebsiteUrl(e.target.value)}
                    placeholder="https://company.example.in"
                  />
                  <Input
                    label="Registered Office Address"
                    value={registeredAddress}
                    onChange={(e) => setRegisteredAddress(e.target.value)}
                    placeholder="Hyderabad / Bengaluru, India"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-800/80">
                  <Input
                    label="Authorized Representative Full Name"
                    value={authorizedRepName}
                    onChange={(e) => setAuthorizedRepName(e.target.value)}
                    placeholder="Talent Lead / Director"
                  />
                  <Input
                    label="Authorized Representative Designation"
                    value={authorizedRepDesignation}
                    onChange={(e) => setAuthorizedRepDesignation(e.target.value)}
                    placeholder="Head of Campus Hiring / Director"
                  />
                  <Input
                    label="Authorized Representative Work Email"
                    type="email"
                    value={authorizedRepEmail}
                    onChange={(e) => setAuthorizedRepEmail(e.target.value)}
                    placeholder="careers@company.example.in"
                  />
                  <Input
                    label="Authorized Representative Phone (Optional)"
                    value={authorizedRepPhone}
                    onChange={(e) => setAuthorizedRepPhone(e.target.value)}
                    placeholder="+91 ..."
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Company Profile &amp; Internship Mandate Notes
                  </label>
                  <textarea
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    rows={3}
                    placeholder="Brief description of engineering/product teams and internship mentorship..."
                    className="w-full rounded-lg border border-slate-800 bg-[#0B0F19] p-3 text-sm text-slate-200 placeholder:text-slate-500"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Notes for Verifier (Optional)
                  </label>
                  <textarea
                    value={verificationNotes}
                    onChange={(e) => setVerificationNotes(e.target.value)}
                    rows={2}
                    placeholder="Context on MCA21 record, MSME Udyam status, or domain verification..."
                    className="w-full rounded-lg border border-slate-800 bg-[#0B0F19] p-3 text-sm text-slate-200 placeholder:text-slate-500"
                  />
                </div>

                <div className="flex flex-wrap justify-end gap-3 pt-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="md"
                    isLoading={submitVerification.isPending}
                    onClick={() => void handleSaveVerification(false)}
                  >
                    Save Draft
                  </Button>
                  <Button
                    type="button"
                    variant="glow"
                    size="md"
                    isLoading={submitVerification.isPending}
                    onClick={() => void handleSaveVerification(true)}
                  >
                    Submit Verification Request
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileCheck2 className="h-4 w-4 text-emerald-400" />
                  <span>Supporting Verification Documents (Private Encrypted Storage)</span>
                </CardTitle>
                <CardDescription>
                  Upload PDF, PNG, or JPG evidence (max 5 MB). Files are stored in the private `company-documents` bucket and accessed only via short-lived signed URLs by your company and authorized verifiers.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <form
                  onSubmit={handleUploadDocument}
                  className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end p-4 rounded-xl border border-slate-800 bg-[#0B0F19]"
                >
                  <Select
                    label="Document Type"
                    value={docType}
                    onChange={(e) => setDocType(e.target.value as CompanyVerificationDocType)}
                    options={DOC_TYPE_OPTIONS}
                  />
                  <div className="space-y-1.5">
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Choose Document (PDF/PNG/JPG)
                    </label>
                    <input
                      type="file"
                      accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                      onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                      className="block w-full text-xs text-slate-300 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border file:border-slate-700 file:text-xs file:font-semibold file:bg-slate-900 file:text-cyan-300 hover:file:bg-slate-800"
                    />
                  </div>
                  <Button
                    type="submit"
                    variant="outline"
                    size="md"
                    disabled={!selectedFile}
                    isLoading={uploadDoc.isPending}
                  >
                    <Upload className="h-4 w-4 mr-1.5" />
                    <span>Upload Evidence</span>
                  </Button>
                </form>

                {(verification?.documents ?? []).length === 0 ? (
                  <p className="text-xs text-slate-400">No supporting documents uploaded yet.</p>
                ) : (
                  <div className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-[#0B0F19]">
                    {verification?.documents.map((doc) => (
                      <div
                        key={doc.id}
                        className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                      >
                        <div className="space-y-0.5">
                          <div className="font-semibold text-white">{doc.originalFilename}</div>
                          <div className="text-slate-400">
                            {doc.documentType} • {(doc.fileSizeBytes / 1024).toFixed(1)} KB • SHA-256:{' '}
                            <span className="font-mono">{doc.fileSha256.slice(0, 12)}...</span>
                          </div>
                        </div>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => void handleOpenDocument(doc.id)}
                        >
                          <ExternalLink className="h-3.5 w-3.5 mr-1" />
                          <span>Inspect</span>
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Verification Audit Trail</CardTitle>
              <CardDescription>
                Server-recorded status transitions and reviewer decisions.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {(verification?.auditLogs ?? []).length === 0 ? (
                <p className="text-slate-400">No verification transitions recorded yet.</p>
              ) : (
                verification?.auditLogs.map((log) => (
                  <div
                    key={log.id}
                    className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-white">{log.action}</span>
                      <Badge variant={log.newStatus === 'VERIFIED' ? 'emerald' : 'slate'}>
                        {log.previousStatus ? `${log.previousStatus} → ` : ''}
                        {log.newStatus}
                      </Badge>
                    </div>
                    {log.notes && <p className="text-slate-300">{log.notes}</p>}
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Planned External Verification Integrations</CardTitle>
              <CardDescription>
                Current release validates format + documents and enforces manual verifier review. These live external APIs are labeled as future integrations:
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {futureList.map((item) => (
                <div
                  key={item.key}
                  className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-200">{item.label}</span>
                    <Badge variant="violet">Future Integration</Badge>
                  </div>
                  <p className="text-slate-400">{item.description}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardLayout>
  );
}
