'use client';

import React, { use, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  CheckCircle2,
  FlaskConical,
  ShieldCheck,
  UploadCloud,
  FileText,
} from 'lucide-react';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useCanonicalCareerPassport,
  useResumes,
  useSandboxCompanies,
  useSubmitSandboxApplication,
} from '@/lib/queries/useOpportunityOs';

export default function SandboxApplicationPortalPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const { user } = useAuth();
  const { data: companies, isLoading } = useSandboxCompanies();
  const { data: canonical } = useCanonicalCareerPassport();
  const { data: resumes } = useResumes();
  const submitMutation = useSubmitSandboxApplication();

  const matchedOpp = (companies ?? [])
    .flatMap((c) => c.opportunities.map((o) => ({ opp: o, company: c })))
    .find((pair) => pair.opp.sourceUrl.endsWith(`/${slug}`) || pair.opp.id === slug);

  const [automationToken, setAutomationToken] = useState<string | null>(null);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [college, setCollege] = useState('');
  const [degree, setDegree] = useState('B.Tech');
  const [cgpa, setCgpa] = useState('');
  const [cgpaEdited, setCgpaEdited] = useState(false);
  const [selectedResumeId, setSelectedResumeId] = useState('');
  const [uploadedFilename, setUploadedFilename] = useState('');
  const [availability, setAvailability] = useState('Immediate / May–July Summer Internship');
  const [portfolioOrGithub, setPortfolioOrGithub] = useState('');
  const [relocationOk, setRelocationOk] = useState(true);
  const [whyInterested, setWhyInterested] = useState('');
  const [summary, setSummary] = useState('');
  const [receipt, setReceipt] = useState<{
    confirmationCode: string;
    companyName: string;
    submittedAt: string;
    resumeFilename?: string | null;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const tok = new URLSearchParams(window.location.search).get('automationToken');
      if (tok) setAutomationToken(tok);
    }
  }, []);

  useEffect(() => {
    const sp = canonical?.studentProfile;
    if (canonical || user) {
      setFullName((prev) => prev || canonical?.fullName || '');
      setEmail((prev) => prev || canonical?.email || user?.email || '');
    }
    if (sp) {
      setCollege((prev) => prev || sp.collegeName || '');
      setDegree((prev) => prev || sp.degree || 'B.Tech');
      if (sp.cgpa != null && !cgpaEdited) {
        setCgpa((prev) => prev || String(sp.cgpa));
      } else if (sp.cgpa == null && !cgpaEdited) {
        setCgpa((prev) => prev || '8.50');
      }
      if (sp.githubUrl || sp.portfolioUrl) {
        setPortfolioOrGithub((prev) => prev || sp.githubUrl || sp.portfolioUrl || '');
      }
      if (sp.careerGoals) {
        setWhyInterested((prev) => prev || sp.careerGoals || '');
      }
      if (sp.bio) {
        setSummary((prev) => prev || sp.bio || '');
      }
    }
    if ((resumes ?? []).length > 0 && !selectedResumeId) {
      setSelectedResumeId(resumes![0].id);
    }
  }, [canonical, resumes, user, selectedResumeId, cgpaEdited]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!matchedOpp) return;
    setErrorMsg(null);
    const chosenResume = (resumes ?? []).find((r) => r.id === selectedResumeId);
    const resolvedFilename =
      uploadedFilename.trim() ||
      (chosenResume ? `${chosenResume.title}.pdf` : undefined);
    const formData = new FormData(e.currentTarget);
    const resolvedWhyInterested = (
      whyInterested || String(formData.get('why_interested') ?? '')
    ).trim();
    const resolvedSummary = (
      summary || String(formData.get('summary') ?? '')
    ).trim();
    const resolvedCgpa = (cgpa || String(formData.get('cgpa') ?? '')).trim();

    if (!user && !automationToken) {
      setErrorMsg('Please sign in first to submit this sandbox application.');
      return;
    }

    try {
      const res = await submitMutation.mutateAsync({
        opportunityId: matchedOpp.opp.id,
        fullName: fullName.trim() || 'NexteRaS Candidate',
        email: email.trim() || 'candidate@nexteras.local',
        college: college.trim() || 'Indian Institute of Technology',
        degree: degree.trim() || 'B.Tech',
        cgpa: resolvedCgpa || undefined,
        summary: resolvedSummary || undefined,
        resumeId: selectedResumeId || undefined,
        resumeFilename: resolvedFilename,
        availability: availability.trim() || undefined,
        relocationOk,
        portfolioOrGithub: portfolioOrGithub.trim() || undefined,
        whyInterested: resolvedWhyInterested || undefined,
        automationToken: automationToken || undefined,
      });
      setReceipt({
        confirmationCode: res.confirmationCode,
        companyName: res.simulationCompanyName,
        submittedAt: res.submittedAt,
        resumeFilename: res.resumeFilename,
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Sandbox submission failed.');
    }
  };

  return (
    <DashboardLayout>
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <Link href="/sandbox/companies" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white">
            <ArrowLeft className="h-4 w-4" />
            <span>Back to Sandbox Partners</span>
          </Link>
          <Badge variant="amber">CONTROLLED SANDBOX APPLICATION FORM</Badge>
        </div>

        <div className="rounded-2xl border border-violet-500/40 bg-violet-950/20 p-5 flex items-start gap-3">
          <FlaskConical className="h-6 w-6 text-violet-300 shrink-0 mt-0.5" />
          <div className="text-xs text-slate-200 space-y-1">
            <div className="font-bold text-white">Environment B — Fictional Simulated Employer Portal</div>
            <p className="text-slate-300">
              Includes full form fields, ATS resume upload, and screening questionnaire for end-to-end manual or M11-approved Playwright testing without contacting real companies.
            </p>
          </div>
        </div>

        {isLoading ? (
          <div className="h-64 rounded-2xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : !matchedOpp ? (
          <div className="p-8 rounded-2xl border border-slate-800 bg-[#0B0F19] text-center text-xs text-slate-400">
            Sandbox application portal not found for slug <span className="font-mono text-white">{slug}</span>.
          </div>
        ) : receipt ? (
          <Card className="border-emerald-500/40 bg-emerald-950/20" data-testid="sandbox-receipt">
            <CardContent className="p-6 space-y-4">
              <div className="flex items-center gap-2 text-emerald-300 font-bold text-lg">
                <CheckCircle2 className="h-6 w-6" />
                <span>Application Confirmed (Sandbox Simulation)</span>
              </div>
              <p className="text-xs text-slate-200">
                Your simulated submission for <strong>{matchedOpp.opp.title}</strong> at{' '}
                <strong>{receipt.companyName}</strong> was recorded cleanly in PostgreSQL.
                {receipt.resumeFilename ? ` Attached resume: ${receipt.resumeFilename}.` : ''}
              </p>
              <div className="p-3 rounded-xl border border-emerald-500/30 bg-[#07110D] font-mono text-xs text-emerald-300">
                Confirmation Receipt: {receipt.confirmationCode} • Recorded {new Date(receipt.submittedAt).toLocaleString()}
              </div>
              <div className="flex gap-3">
                <Link href="/applications" className="px-4 py-2 rounded-lg bg-emerald-600 text-xs font-bold text-white">
                  View in Applications
                </Link>
                <Link href="/sandbox/companies" className="px-4 py-2 rounded-lg border border-slate-700 text-xs text-slate-200">
                  Explore Other Sandbox Partners
                </Link>
              </div>
            </CardContent>
          </Card>
        ) : (
          <Card className="border-slate-800">
            <CardHeader>
              <CardTitle className="flex items-center justify-between gap-2 flex-wrap">
                <span>Apply: {matchedOpp.opp.title}</span>
                <span className="text-xs font-normal text-violet-300">{matchedOpp.company.name}</span>
              </CardTitle>
              <p className="text-xs text-slate-400 mt-1">
                {matchedOpp.opp.location} • {matchedOpp.opp.stipendOrSalary || 'Competitive Stipend'} •{' '}
                Skills: {(matchedOpp.opp.requiredSkills ?? []).join(', ') || 'General Engineering'}
              </p>
            </CardHeader>
            <CardContent>
              {errorMsg && (
                <div className="mb-4 p-3 rounded-lg border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
                  {errorMsg}
                </div>
              )}
              <form onSubmit={handleSubmit} className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">Full Name *</span>
                    <input
                      id="full_name"
                      name="full_name"
                      autoComplete="name"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      placeholder="Full Name"
                    />
                  </label>
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">Email Address *</span>
                    <input
                      id="email"
                      name="email"
                      type="email"
                      autoComplete="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      placeholder="demo.student@example.com"
                    />
                  </label>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">College / University *</span>
                    <input
                      id="college"
                      name="college"
                      required
                      value={college}
                      onChange={(e) => setCollege(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      placeholder="IIT / NIT / University"
                    />
                  </label>
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">Degree *</span>
                    <input
                      id="degree"
                      name="degree"
                      required
                      value={degree}
                      onChange={(e) => setDegree(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      placeholder="B.Tech"
                    />
                  </label>
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">CGPA</span>
                    <input
                      id="cgpa"
                      name="cgpa"
                      value={cgpa}
                      onChange={(e) => {
                        setCgpaEdited(true);
                        setCgpa(e.target.value);
                      }}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      placeholder="8.50"
                    />
                  </label>
                </div>

                <div className="rounded-xl border border-slate-800 bg-[#0B0F19] p-4 space-y-3">
                  <div className="font-semibold text-cyan-300 flex items-center gap-1.5">
                    <UploadCloud className="h-4 w-4" />
                    <span>Resume Attachment (Generated or Local File)</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <label className="space-y-1 block">
                      <span className="text-slate-400">Select Saved NexteRaS Resume</span>
                      <select
                        id="resume_id"
                        name="resume_id"
                        value={selectedResumeId}
                        onChange={(e) => setSelectedResumeId(e.target.value)}
                        className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      >
                        <option value="">Attach local PDF/DOCX below...</option>
                        {(resumes ?? []).map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.title}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="space-y-1 block">
                      <span className="text-slate-400">Or Upload Resume File (PDF/DOCX)</span>
                      <input
                        id="resume_file"
                        name="resume"
                        type="file"
                        accept=".pdf,.docx,.txt"
                        onChange={(e) => setUploadedFilename(e.target.files?.[0]?.name || '')}
                        className="w-full text-slate-300 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-slate-800 file:text-cyan-300"
                      />
                    </label>
                  </div>
                  {uploadedFilename && (
                    <div className="text-[11px] text-emerald-300 flex items-center gap-1">
                      <FileText className="h-3.5 w-3.5" />
                      <span>Attached file: {uploadedFilename}</span>
                    </div>
                  )}
                </div>

                <div className="rounded-xl border border-slate-800 bg-[#0B0F19] p-4 space-y-3">
                  <div className="font-semibold text-violet-300">Employer Screening Questionnaire</div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <label className="space-y-1 block">
                      <span className="text-slate-300 font-medium">Earliest Availability *</span>
                      <input
                        id="availability"
                        name="availability"
                        required
                        value={availability}
                        onChange={(e) => setAvailability(e.target.value)}
                        className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                      />
                    </label>
                    <label className="space-y-1 block">
                      <span className="text-slate-300 font-medium">GitHub / Portfolio Link</span>
                      <input
                        id="portfolio_or_github"
                        name="portfolio_or_github"
                        value={portfolioOrGithub}
                        onChange={(e) => setPortfolioOrGithub(e.target.value)}
                        className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-slate-100"
                        placeholder="https://github.com/username"
                      />
                    </label>
                  </div>
                  <label className="space-y-1 block">
                    <span className="text-slate-300 font-medium">Why do you want to join {matchedOpp.company.name}? *</span>
                    <textarea
                      id="why_interested"
                      name="why_interested"
                      required
                      rows={2}
                      value={whyInterested}
                      onChange={(e) => setWhyInterested(e.target.value)}
                      className="w-full rounded-lg border border-slate-800 bg-slate-900 p-2.5 text-slate-100"
                      placeholder="Explain relevant stack alignment and motivation..."
                    />
                  </label>
                  <label className="flex items-center gap-2 text-slate-300 pt-1">
                    <input
                      id="relocation_ok"
                      type="checkbox"
                      name="relocation_ok"
                      checked={relocationOk}
                      onChange={(e) => setRelocationOk(e.target.checked)}
                    />
                    <span>
                      I confirm ability to join{' '}
                      {/hybrid|remote|onsite/i.test(matchedOpp.opp.location)
                        ? matchedOpp.opp.location
                        : `${matchedOpp.opp.location} / Hybrid`}{' '}
                      schedule.
                    </span>
                  </label>
                </div>

                <label className="space-y-1 block">
                  <span className="text-slate-300 font-medium">Technical Summary / Cover Note</span>
                  <textarea
                    id="summary"
                    name="summary"
                    rows={3}
                    value={summary}
                    onChange={(e) => setSummary(e.target.value)}
                    className="w-full rounded-lg border border-slate-800 bg-slate-900 p-3 text-slate-100"
                    placeholder="Highlight relevant coursework, projects, and technical stack..."
                  />
                </label>

                <div className="pt-2 flex items-center justify-between gap-3 flex-wrap">
                  <span className="text-[11px] text-slate-400 flex items-center gap-1">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                    <span>Protected Sandbox Route (No External Network Requests)</span>
                  </span>
                  <Button
                    type="submit"
                    variant="glow"
                    size="md"
                    disabled={!user && !automationToken}
                    isLoading={submitMutation.isPending}
                  >
                    Submit Sandbox Application
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
}
