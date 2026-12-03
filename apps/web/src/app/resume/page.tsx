'use client';

import React, { useEffect, useRef, useState } from 'react';
import {
  FileText,
  UploadCloud,
  Sparkles,
  Download,
  CheckCircle2,
  AlertCircle,
  ShieldCheck,
  Wand2,
  Save,
  History,
  Trash2,
} from 'lucide-react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { useAuth } from '@/components/auth/AuthProvider';
import { trackEvent } from '@/lib/observability/posthog';
import {
  useAnalyzeResume,
  useCanonicalCareerPassport,
  useDeleteResume,
  useGenerateResumeFromPassport,
  useOpportunities,
  useResumes,
  useResumeVersions,
  useTailorResume,
  useUpdateResume,
  useUploadResume,
} from '@/lib/queries/useOpportunityOs';
import type { ResumeAnalyzeResult, ResumeCustomizationResult } from '@opportunity-os/shared-types';

export default function ResumePage() {
  const { user, apiClient } = useAuth();
  const { data: canonical } = useCanonicalCareerPassport();
  const { data: resumes, isLoading } = useResumes();
  const { data: oppPage } = useOpportunities({ limit: 40 });
  const uploadMutation = useUploadResume();
  const generateMutation = useGenerateResumeFromPassport();
  const updateMutation = useUpdateResume();
  const deleteMutation = useDeleteResume();
  const analyzeMutation = useAnalyzeResume();
  const tailorMutation = useTailorResume();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedResumeId, setSelectedResumeId] = useState<string>('');
  const [selectedOpportunityId, setSelectedOpportunityId] = useState<string>('');
  const [selectedVersionNum, setSelectedVersionNum] = useState<number | null>(null);
  const [customFocus, setCustomFocus] = useState<string>('');
  const [analysis, setAnalysis] = useState<ResumeAnalyzeResult | null>(null);
  const [tailorRes, setTailorRes] = useState<ResumeCustomizationResult | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [downloadingFormat, setDownloadingFormat] = useState<'pdf' | 'docx' | null>(null);

  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editSummary, setEditSummary] = useState('');
  const [editSkillsCsv, setEditSkillsCsv] = useState('');

  const resumeList = resumes ?? [];
  const activeResume =
    resumeList.find((r) => r.id === selectedResumeId) ?? resumeList[0] ?? null;
  const opportunities = oppPage?.items ?? [];
  const { data: versions } = useResumeVersions(activeResume?.id ?? null);
  const versionList = versions ?? [];
  const activeVersion =
    versionList.find((v) => v.versionNumber === selectedVersionNum) ?? versionList[0] ?? null;
  const previewContent = (activeVersion?.content ?? activeResume?.masterContent ?? {}) as Record<
    string,
    unknown
  >;

  useEffect(() => {
    if (!activeResume || editing) return;
    const content = (activeVersion?.content ?? activeResume.masterContent ?? {}) as Record<
      string,
      unknown
    >;
    setEditTitle(activeResume.title);
    setEditSummary(String(content.tailored_summary || content.summary || ''));
    const rawSkills = (content.normalized_skills || content.skills || []) as string[];
    setEditSkillsCsv(Array.isArray(rawSkills) ? rawSkills.join(', ') : '');
  }, [activeResume, activeVersion, editing]);

  const handleGenerateFromPassport = async () => {
    setErrorMsg(null);
    setStatusMsg(null);
    trackEvent('resume_generation_started', {
      mode: 'from_passport',
      hasTargetOpportunity: Boolean(selectedOpportunityId),
    });
    try {
      const created = await generateMutation.mutateAsync({
        opportunityId: selectedOpportunityId || undefined,
        customFocus: customFocus.trim() || undefined,
      });
      trackEvent('resume_generation_completed', {
        mode: 'from_passport',
        hasTargetOpportunity: Boolean(selectedOpportunityId),
      });
      setSelectedResumeId(created.id);
      setSelectedVersionNum(null);
      setStatusMsg(
        `Generated ATS Master Resume "${created.title}" directly from Canonical Career Passport.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : 'Unable to generate resume from Career Passport.'
      );
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const uploaded = await uploadMutation.mutateAsync({ file, syncToProfile: true });
      setSelectedResumeId(uploaded.id);
      setSelectedVersionNum(null);
      setStatusMsg(`Uploaded & indexed "${uploaded.title}" cleanly.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Resume upload failed.');
    } finally {
      e.target.value = '';
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeResume) return;
    setErrorMsg(null);
    setStatusMsg(null);
    const parsedSkills = editSkillsCsv
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    const trimmedSummary = editSummary.trim();
    try {
      const updated = await updateMutation.mutateAsync({
        resumeId: activeResume.id,
        title: editTitle.trim() || activeResume.title,
        masterContent: {
          ...previewContent,
          summary: trimmedSummary,
          ...(previewContent.tailored_summary !== undefined
            ? { tailored_summary: trimmedSummary }
            : {}),
          skills: parsedSkills,
          normalized_skills: parsedSkills,
        },
      });
      setEditing(false);
      setSelectedVersionNum(null);
      setStatusMsg(`Saved updated sections for "${updated.title}" as a new immutable version.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to save resume edits.');
    }
  };

  const handleDeleteResume = async () => {
    if (!activeResume) return;
    setErrorMsg(null);
    setStatusMsg(null);
    const deletedTitle = activeResume.title;
    try {
      await deleteMutation.mutateAsync(activeResume.id);
      setConfirmDelete(false);
      setEditing(false);
      setSelectedResumeId('');
      setSelectedVersionNum(null);
      setAnalysis(null);
      setTailorRes(null);
      setStatusMsg(`Deleted resume "${deletedTitle}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to delete resume.');
    }
  };

  const handleAnalyze = async () => {
    if (!activeResume) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await analyzeMutation.mutateAsync({
        resumeId: activeResume.id,
        opportunityId: selectedOpportunityId || undefined,
      });
      setAnalysis(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Resume analysis failed.');
    }
  };

  const handleTailor = async () => {
    if (!activeResume || !selectedOpportunityId) {
      setErrorMsg('Select a target opportunity to generate an NLI-tailored resume version.');
      return;
    }
    setErrorMsg(null);
    setStatusMsg(null);
    trackEvent('resume_generation_started', {
      mode: 'tailor',
      hasTargetOpportunity: true,
    });
    try {
      const res = await tailorMutation.mutateAsync({
        resumeId: activeResume.id,
        opportunityId: selectedOpportunityId,
        customFocus: customFocus.trim() || undefined,
      });
      trackEvent('resume_generation_completed', {
        mode: 'tailor',
        alignmentScore: Math.round(res.alignmentScore),
      });
      setTailorRes(res);
      setSelectedVersionNum(res.versionNumber);
      setStatusMsg(
        `Created Tailored Version v${res.versionNumber} (${Math.round(res.alignmentScore)}% ATS alignment).`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Resume tailoring failed.');
    }
  };

  const handleDownloadFile = async (format: 'pdf' | 'docx') => {
    if (!activeResume) return;
    setErrorMsg(null);
    setDownloadingFormat(format);
    try {
      const versionToFetch = selectedVersionNum ?? activeVersion?.versionNumber ?? undefined;
      const blob = await apiClient.fetchResumeFile(activeResume.id, format, versionToFetch);
      const blobUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = blobUrl;
      a.download = `nexteras-resume-${activeResume.id}-v${versionToFetch ?? 1}.${format}`;
      a.click();
      URL.revokeObjectURL(blobUrl);
      setStatusMsg(
        `Exported "${activeResume.title}" (v${versionToFetch ?? 1}) as ${format.toUpperCase()}.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : `${format.toUpperCase()} download failed.`);
    } finally {
      setDownloadingFormat(null);
    }
  };

  const tailoredBullets = (previewContent.tailored_bullets as string[]) ?? [];
  const matchedSkills = (previewContent.matched_skills as string[]) ?? [];
  const missingSkills = (previewContent.missing_skills as string[]) ?? [];
  const masterSkills = ((previewContent.normalized_skills || previewContent.skills || []) as string[]);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">ATS Resume Studio</h1>
              <Badge variant="emerald">Career Passport Grounded • NLI Guardrail</Badge>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Auto-generate resumes from your Career Passport, upload PDF/DOCX, edit sections, tailor per job, and export ATS PDF or DOCX.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              id="resume-upload-input"
              name="resumeFile"
              aria-label="Upload PDF or DOCX resume file"
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt,.md,.json"
              onChange={(e) => void handleFileUpload(e)}
              className="hidden"
            />
            <Button
              variant="glow"
              size="sm"
              disabled={!user}
              isLoading={generateMutation.isPending}
              onClick={() => void handleGenerateFromPassport()}
            >
              <Wand2 className="h-4 w-4 mr-1.5" />
              <span>Generate from Career Passport</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!user}
              isLoading={uploadMutation.isPending}
              onClick={() => fileInputRef.current?.click()}
            >
              <UploadCloud className="h-4 w-4 mr-1.5" />
              <span>Upload File</span>
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={!activeResume}
              isLoading={analyzeMutation.isPending}
              onClick={() => void handleAnalyze()}
            >
              <FileText className="h-4 w-4 mr-1.5" />
              <span>ATS Check</span>
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={!activeResume || !selectedOpportunityId}
              isLoading={tailorMutation.isPending}
              onClick={() => void handleTailor()}
            >
              <Sparkles className="h-4 w-4 mr-1.5" />
              <span>Tailor to Opportunity</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!activeResume || downloadingFormat !== null}
              isLoading={downloadingFormat === 'pdf'}
              onClick={() => void handleDownloadFile('pdf')}
            >
              <Download className="h-4 w-4 mr-1" />
              <span>PDF</span>
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!activeResume || downloadingFormat !== null}
              isLoading={downloadingFormat === 'docx'}
              onClick={() => void handleDownloadFile('docx')}
            >
              <Download className="h-4 w-4 mr-1" />
              <span>DOCX</span>
            </Button>
          </div>
        </div>

        {statusMsg && (
          <div className="p-4 rounded-xl border border-emerald-500/40 bg-emerald-950/30 text-emerald-300 text-xs flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{statusMsg}</span>
          </div>
        )}

        {errorMsg && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-rose-200 text-xs flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {isLoading ? (
          <div className="h-40 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : !activeResume ? (
          <Card>
            <CardContent className="p-8 text-center space-y-4">
              <div className="text-base font-bold text-white">Create Your First ATS Resume in One Click</div>
              <p className="text-xs text-slate-400 max-w-lg mx-auto">
                No file upload needed — click below to synthesize an ATS-formatted Master Resume straight from{' '}
                <span className="text-cyan-300 font-semibold">{canonical?.fullName || 'your Career Passport'}</span>{' '}
                (academic details, skills, projects, experience &amp; coursework), or upload an existing PDF/DOCX.
              </p>
              <div className="flex justify-center gap-3">
                <Button
                  variant="glow"
                  size="md"
                  disabled={!user}
                  isLoading={generateMutation.isPending}
                  onClick={() => void handleGenerateFromPassport()}
                >
                  <Wand2 className="h-4 w-4 mr-1.5" />
                  <span>Auto-Create Resume from Career Passport</span>
                </Button>
                <Button variant="outline" size="md" disabled={!user} onClick={() => fileInputRef.current?.click()}>
                  <UploadCloud className="h-4 w-4 mr-1.5" />
                  <span>Upload PDF / DOCX</span>
                </Button>
              </div>
            </CardContent>
          </Card>
        ) : (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1">
                <label htmlFor="active-resume-select" className="text-[11px] font-bold uppercase text-slate-400">
                  Active Resume Record
                </label>
                <select
                  id="active-resume-select"
                  name="activeResumeId"
                  value={activeResume.id}
                  onChange={(e) => {
                    setSelectedResumeId(e.target.value);
                    setSelectedVersionNum(null);
                    setConfirmDelete(false);
                    setEditing(false);
                    setTailorRes(null);
                    setAnalysis(null);
                  }}
                  className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-xs text-slate-200"
                >
                  {resumeList.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="version-history-select" className="text-[11px] font-bold uppercase text-slate-400">
                  Version History ({versionList.length})
                </label>
                <select
                  id="version-history-select"
                  name="versionNumber"
                  value={selectedVersionNum ?? activeVersion?.versionNumber ?? ''}
                  onChange={(e) => setSelectedVersionNum(e.target.value ? Number(e.target.value) : null)}
                  className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-xs text-slate-200"
                >
                  {versionList.length === 0 ? (
                    <option value="">v1 (Master Content)</option>
                  ) : (
                    versionList.map((v) => {
                      const target = (v.content?.target_opportunity as Record<string, unknown> | undefined)?.title;
                      return (
                        <option key={v.id} value={v.versionNumber}>
                          v{v.versionNumber} {target ? `— Tailored: ${String(target)}` : '— Master / Edited'}
                        </option>
                      );
                    })
                  )}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between gap-2">
                  <div>
                    <CardTitle>{activeResume.title}</CardTitle>
                    <p className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-1">
                      <History className="h-3 w-3" />
                      <span>
                        Viewing Version v{activeVersion?.versionNumber ?? 1}
                        {previewContent.generated_from === 'canonical_career_passport'
                          ? ' • Synced from Career Passport'
                          : ''}
                      </span>
                    </p>
                  </div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setConfirmDelete(false);
                        setEditing((v) => !v);
                      }}
                    >
                      {editing ? 'Cancel' : 'Edit Sections'}
                    </Button>
                    {confirmDelete ? (
                      <div className="flex items-center gap-1.5">
                        <Button
                          variant="danger"
                          size="sm"
                          isLoading={deleteMutation.isPending}
                          onClick={() => void handleDeleteResume()}
                        >
                          <Trash2 className="h-3.5 w-3.5 mr-1" />
                          <span>Confirm Delete</span>
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setConfirmDelete(false)}
                        >
                          Keep
                        </Button>
                      </div>
                    ) : (
                      <Button
                        variant="outline"
                        size="sm"
                        aria-label="Delete resume"
                        onClick={() => setConfirmDelete(true)}
                      >
                        <Trash2 className="h-3.5 w-3.5 mr-1" />
                        <span>Delete</span>
                      </Button>
                    )}
                    <Badge variant="emerald">Active</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 text-xs">
                  {editing ? (
                    <form onSubmit={handleSaveEdit} className="space-y-3">
                      <Input label="Resume Title" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                      <div>
                        <label htmlFor="edit-summary-textarea" className="block text-xs font-semibold text-slate-300 mb-1">
                          Professional Summary
                        </label>
                        <textarea
                          id="edit-summary-textarea"
                          name="summary"
                          rows={4}
                          value={editSummary}
                          onChange={(e) => setEditSummary(e.target.value)}
                          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 text-xs text-slate-100"
                        />
                      </div>
                      <Input
                        label="Technical Skills (comma separated)"
                        value={editSkillsCsv}
                        onChange={(e) => setEditSkillsCsv(e.target.value)}
                      />
                      <Button type="submit" variant="glow" size="sm" isLoading={updateMutation.isPending}>
                        <Save className="h-4 w-4 mr-1.5" />
                        <span>Save New Version</span>
                      </Button>
                    </form>
                  ) : (
                    <>
                      {(previewContent.tailored_summary || previewContent.summary) ? (
                        <div className="space-y-1">
                          <div className="text-slate-400 uppercase font-bold text-[10px]">
                            {previewContent.tailored_summary ? 'Tailored Summary' : 'Professional Summary'}
                          </div>
                          <p className="text-slate-200 leading-relaxed rounded-lg border border-slate-800 bg-[#0B0F19] p-3">
                            {String(previewContent.tailored_summary || previewContent.summary)}
                          </p>
                        </div>
                      ) : null}

                      <div className="space-y-1">
                        <div className="text-slate-400 uppercase font-bold text-[10px]">Skills ({masterSkills.length})</div>
                        <div className="flex flex-wrap gap-1.5">
                          {masterSkills.map((sk) => (
                            <span key={sk} className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-700">
                              {sk}
                            </span>
                          ))}
                        </div>
                      </div>

                      {tailoredBullets.length > 0 && (
                        <div className="space-y-1.5">
                          <div className="text-emerald-300 uppercase font-bold text-[10px] flex items-center gap-1">
                            <ShieldCheck className="h-3.5 w-3.5" />
                            <span>NLI-Verified Tailored Highlights</span>
                          </div>
                          <ul className="space-y-1.5">
                            {tailoredBullets.map((b, idx) => (
                              <li key={idx} className="p-2 rounded border border-emerald-500/20 bg-emerald-950/15 text-slate-200">
                                • {b}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {activeResume.masterContent?.rawText && tailoredBullets.length === 0 ? (
                        <div className="space-y-1">
                          <div className="text-slate-400 uppercase font-bold text-[10px]">Extracted Text Preview</div>
                          <pre className="max-h-52 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-800 bg-[#0B0F19] p-3 text-[11px] text-slate-300">
                            {String(activeResume.masterContent.rawText)}
                          </pre>
                        </div>
                      ) : null}
                    </>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Target Opportunity &amp; NLI Grounding</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 text-xs">
                  <div className="space-y-1">
                    <label htmlFor="target-opportunity-select" className="block text-xs font-semibold text-slate-300">
                      Target Opportunity
                    </label>
                    <select
                      id="target-opportunity-select"
                      name="targetOpportunityId"
                      value={selectedOpportunityId}
                      onChange={(e) => setSelectedOpportunityId(e.target.value)}
                      className="w-full h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-xs text-slate-200"
                    >
                    <option value="">Select opportunity for ATS gap check / tailoring...</option>
                    {opportunities.map((opp) => (
                      <option key={opp.id} value={opp.id}>
                        {opp.title} — {opp.organization}
                      </option>
                    ))}
                  </select>
                  </div>

                  <Input
                    label="Optional Tailoring Focus"
                    value={customFocus}
                    onChange={(e) => setCustomFocus(e.target.value)}
                    placeholder="e.g. Emphasize distributed FastAPI backend & pgvector optimization"
                  />

                  {analysis && (
                    <div className="p-3.5 rounded-xl border border-cyan-500/30 bg-cyan-950/20 space-y-2">
                      <div className="font-bold text-cyan-300">
                        ATS Completeness: {Math.round(analysis.completenessScore)}%
                      </div>
                      <div>Matched Skills: {analysis.matchedSkills.join(', ') || '—'}</div>
                      <div>Missing Skills: {analysis.missingSkills.join(', ') || 'None'}</div>
                      {analysis.recommendations.map((rec, i) => (
                        <div key={i} className="text-slate-300">• {rec}</div>
                      ))}
                    </div>
                  )}

                  {(tailorRes || Boolean(previewContent.tailoring_rationale)) && (
                    <div className="p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-950/20 space-y-2">
                      <div className="font-bold text-emerald-300">
                        {tailorRes
                          ? `Tailored Version v${tailorRes.versionNumber} • Alignment ${Math.round(tailorRes.alignmentScore)}%`
                          : 'Tailored Resume Comparison'}
                      </div>
                      {previewContent.tailoring_rationale ? (
                        <p className="text-slate-200">{String(previewContent.tailoring_rationale)}</p>
                      ) : null}
                      {matchedSkills.length > 0 && (
                        <div>Matched: {matchedSkills.join(', ')}</div>
                      )}
                      {missingSkills.length > 0 && (
                        <div className="text-amber-300">Skill Gaps to Address: {missingSkills.join(', ')}</div>
                      )}
                      {tailorRes && (
                        <div className="text-[11px] text-slate-300 pt-1">
                          NLI Verified Claims: {tailorRes.verifiedClaims.length} • Unsupported Rejected:{' '}
                          {tailorRes.rejectedClaims.length}
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
