'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Award,
  ShieldCheck,
  Copy,
  Check,
  Plus,
  GraduationCap,
  Trash2,
  Edit3,
  Briefcase,
  FileText,
  Save,
} from 'lucide-react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useAddCareerPassportItem,
  useAddEducation,
  useCanonicalCareerPassport,
  useDeleteCareerPassportItem,
  useDeleteEducation,
  usePatchCanonicalCareerPassport,
} from '@/lib/queries/useOpportunityOs';

type PassportCategory =
  | 'projects'
  | 'work_experience'
  | 'certifications'
  | 'coursework'
  | 'verified_achievements';

export default function CareerPassportPage() {
  const { user } = useAuth();
  const { data: canonical, isLoading, error } = useCanonicalCareerPassport();
  const patchCanonical = usePatchCanonicalCareerPassport();
  const addItem = useAddCareerPassportItem();
  const deleteItem = useDeleteCareerPassportItem();
  const addEducation = useAddEducation();
  const deleteEducation = useDeleteEducation();

  const [copied, setCopied] = useState(false);
  const [editingProfile, setEditingProfile] = useState(false);
  const [category, setCategory] = useState<PassportCategory>('projects');
  const [itemTitle, setItemTitle] = useState('');
  const [itemDetail, setItemDetail] = useState('');
  const [formMsg, setFormMsg] = useState<string | null>(null);

  const [eduInstitution, setEduInstitution] = useState('');
  const [eduDegree, setEduDegree] = useState('');
  const [eduField, setEduField] = useState('');
  const [eduStartYear, setEduStartYear] = useState('2023');
  const [eduEndYear, setEduEndYear] = useState('2027');
  const [eduScore, setEduScore] = useState('');

  const [draft, setDraft] = useState({
    fullName: '',
    phone: '',
    linkedinUrl: '',
    githubUrl: '',
    portfolioUrl: '',
    collegeName: '',
    degree: 'B.Tech',
    branch: 'Computer Science',
    graduationYear: '2027',
    cgpa: '8.5',
    skillsCsv: '',
    interestsCsv: '',
    preferredRolesCsv: '',
    preferredLocationsCsv: '',
    preferredIndustriesCsv: '',
    languagesCsv: 'English, Hindi',
    careerGoals: '',
    bio: '',
  });

  useEffect(() => {
    if (!canonical) return;
    const sp = canonical.studentProfile;
    setDraft({
      fullName: canonical.fullName ?? '',
      phone: sp?.phone ?? '',
      linkedinUrl: sp?.linkedinUrl ?? '',
      githubUrl: sp?.githubUrl ?? '',
      portfolioUrl: sp?.portfolioUrl ?? '',
      collegeName: sp?.collegeName ?? '',
      degree: sp?.degree ?? 'B.Tech',
      branch: sp?.branch ?? 'Computer Science',
      graduationYear: String(sp?.graduationYear ?? 2027),
      cgpa: sp?.cgpa != null ? String(sp.cgpa) : '',
      skillsCsv: (sp?.skills ?? []).join(', '),
      interestsCsv: (sp?.interests ?? []).join(', '),
      preferredRolesCsv: (sp?.preferredRoles ?? []).join(', '),
      preferredLocationsCsv: (sp?.preferredLocations ?? []).join(', '),
      preferredIndustriesCsv: (sp?.preferredIndustries ?? []).join(', '),
      languagesCsv: (sp?.languages ?? []).join(', '),
      careerGoals: sp?.careerGoals ?? '',
      bio: sp?.bio ?? '',
    });
  }, [canonical]);

  const splitCsv = (val: string) =>
    val
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

  const handleSaveCanonicalProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormMsg(null);
    try {
      await patchCanonical.mutateAsync({
        fullName: draft.fullName.trim() || undefined,
        phone: draft.phone.trim() || null,
        linkedinUrl: draft.linkedinUrl.trim() || null,
        githubUrl: draft.githubUrl.trim() || null,
        portfolioUrl: draft.portfolioUrl.trim() || null,
        collegeName: draft.collegeName.trim() || 'University Student',
        degree: draft.degree.trim() || 'B.Tech',
        branch: draft.branch.trim() || 'Computer Science',
        graduationYear: Number(draft.graduationYear) || 2027,
        cgpa: draft.cgpa.trim() ? Number(draft.cgpa) : undefined,
        skills: splitCsv(draft.skillsCsv),
        interests: splitCsv(draft.interestsCsv),
        preferredRoles: splitCsv(draft.preferredRolesCsv),
        preferredLocations: splitCsv(draft.preferredLocationsCsv),
        preferredIndustries: splitCsv(draft.preferredIndustriesCsv),
        languages: splitCsv(draft.languagesCsv),
        careerGoals: draft.careerGoals.trim() || null,
        bio: draft.bio.trim() || null,
      });
      setEditingProfile(false);
      setFormMsg(
        'Canonical Career Passport updated across PostgreSQL, 384-d embeddings, matching, and Resume Studio.'
      );
    } catch (err) {
      setFormMsg(err instanceof Error ? err.message : 'Unable to save Career Passport changes.');
    }
  };

  const handleCopyShareLink = async () => {
    const id = canonical?.careerPassport?.id || 'draft';
    const shareUrl = `${window.location.origin}/career-passport?id=${id}`;
    try {
      await navigator.clipboard.writeText(shareUrl);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = shareUrl;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    setCopied(true);
    setFormMsg(`Copied Career Passport share link: ${shareUrl}`);
    window.setTimeout(() => setCopied(false), 2500);
  };

  const handleAddItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!itemTitle.trim()) return;
    setFormMsg(null);
    try {
      await addItem.mutateAsync({
        category,
        item: {
          title: itemTitle.trim(),
          description: itemDetail.trim() || itemTitle.trim(),
          verifiedSource: 'student_submitted',
          addedAt: new Date().toISOString(),
        },
      });
      setItemTitle('');
      setItemDetail('');
      setFormMsg('Record added to Canonical Career Passport and synced with embeddings.');
    } catch (err) {
      setFormMsg(err instanceof Error ? err.message : 'Unable to add item.');
    }
  };

  const handleAddEducation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!eduInstitution.trim() || !eduDegree.trim() || !eduField.trim()) return;
    setFormMsg(null);
    try {
      await addEducation.mutateAsync({
        institution: eduInstitution.trim(),
        degree: eduDegree.trim(),
        fieldOfStudy: eduField.trim(),
        startYear: Number(eduStartYear) || 2023,
        endYear: eduEndYear.trim() ? Number(eduEndYear) : null,
        score: eduScore.trim() || null,
      });
      setEduInstitution('');
      setEduDegree('');
      setEduField('');
      setEduScore('');
      setFormMsg('Education history record added to PostgreSQL.');
    } catch (err) {
      setFormMsg(err instanceof Error ? err.message : 'Unable to save education record.');
    }
  };

  const studentProfile = canonical?.studentProfile;
  const passport = canonical?.careerPassport;
  const educationRows = canonical?.education ?? [];
  const displayName = canonical?.fullName || user?.email?.split('@')[0] || 'Student';
  const totalCredentials =
    (passport?.certifications?.length ?? 0) +
    (passport?.verifiedAchievements?.length ?? 0) +
    (passport?.coursework?.length ?? 0);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Canonical Career Passport</h1>
              <Badge variant="cyan">Single Source of Truth</Badge>
              {canonical && (
                <Badge variant={canonical.completenessScore >= 75 ? 'emerald' : 'amber'}>
                  {canonical.completenessScore}% Complete
                </Badge>
              )}
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Authoritative student record powering Semantic Matching, ATS Resume Synthesis, Applications, Agents &amp; Interviews.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {user && (
              <Button variant="outline" size="sm" onClick={() => setEditingProfile((v) => !v)}>
                <Edit3 className="h-4 w-4 mr-1.5" />
                <span>{editingProfile ? 'Cancel Edit' : 'Edit Profile & Goals'}</span>
              </Button>
            )}
            <Link href="/resume">
              <Button variant="glow" size="sm">
                <FileText className="h-4 w-4 mr-1.5" />
                <span>Build ATS Resume</span>
              </Button>
            </Link>
            <Button variant="outline" size="sm" onClick={() => void handleCopyShareLink()}>
              {copied ? <Check className="h-4 w-4 mr-1.5 text-emerald-400" /> : <Copy className="h-4 w-4 mr-1.5" />}
              <span>{copied ? 'Copied Link' : 'Share Passport'}</span>
            </Button>
          </div>
        </div>

        {formMsg && (
          <div className="p-3 rounded-xl border border-cyan-500/30 bg-cyan-950/20 text-xs text-cyan-200">
            {formMsg}
          </div>
        )}

        {error && (
          <div className="p-4 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200">
            Sign in or edit your profile below to initialize your Canonical Career Passport.
          </div>
        )}

        {isLoading ? (
          <div className="h-48 rounded-2xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : (
          <>
            <div className="rounded-2xl border-2 border-cyan-500/30 bg-gradient-to-br from-[#0B132B] via-[#090D16] to-[#070B14] p-6 sm:p-8 shadow-2xl relative overflow-hidden">
              <div className="absolute top-0 right-0 p-8 opacity-10 pointer-events-none">
                <Award className="h-64 w-64 text-cyan-400" />
              </div>

              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 relative z-10 pb-6 border-b border-slate-800/80">
                <div className="flex items-center gap-4">
                  <div className="h-16 w-16 rounded-2xl bg-gradient-to-tr from-cyan-600 to-indigo-600 p-0.5 shadow-xl">
                    <div className="h-full w-full rounded-2xl bg-[#090D16] flex items-center justify-center font-black text-2xl text-cyan-300">
                      {displayName.charAt(0).toUpperCase()}
                    </div>
                  </div>
                  <div>
                    <h2 className="text-xl sm:text-2xl font-black text-white">{displayName}</h2>
                    <p className="text-xs sm:text-sm text-cyan-300 font-medium">
                      {studentProfile?.bio || 'Complete Career Passport Headline & Goals'}
                    </p>
                    <div className="text-xs text-slate-400 mt-0.5">
                      {studentProfile?.collegeName || 'Set your college'} • Batch of{' '}
                      {studentProfile?.graduationYear || 2027}
                    </div>
                    {(studentProfile?.phone || studentProfile?.githubUrl || studentProfile?.linkedinUrl) && (
                      <div className="flex flex-wrap gap-3 text-[11px] text-slate-300 mt-2">
                        {studentProfile.phone && <span>Phone: {studentProfile.phone}</span>}
                        {studentProfile.githubUrl && <span>GitHub: {studentProfile.githubUrl}</span>}
                        {studentProfile.linkedinUrl && <span>LinkedIn: {studentProfile.linkedinUrl}</span>}
                      </div>
                    )}
                  </div>
                </div>

                <div className="text-left sm:text-right space-y-1">
                  <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Passport UUID:</div>
                  <div className="font-mono text-xs font-bold text-cyan-400 bg-slate-900/80 px-3 py-1 rounded-lg border border-slate-800">
                    {passport?.id || 'Initialized on first profile save'}
                  </div>
                  <div className="text-[11px] text-emerald-400 flex items-center gap-1 justify-start sm:justify-end">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span>RLS + 384-d Embedding Synced</span>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-6 relative z-10 text-xs">
                <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/80">
                  <span className="text-slate-400">Cumulative CGPA</span>
                  <div className="text-lg font-bold text-white mt-1">
                    {studentProfile?.cgpa != null ? `${studentProfile.cgpa} / 10.0` : '—'}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/80">
                  <span className="text-slate-400">Degree &amp; Branch</span>
                  <div className="text-lg font-bold text-white mt-1 truncate">
                    {studentProfile ? `${studentProfile.degree} ${studentProfile.branch}` : '—'}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/80">
                  <span className="text-slate-400">Projects &amp; Experience</span>
                  <div className="text-lg font-bold text-cyan-400 mt-1">
                    {(passport?.projects?.length ?? 0) + (passport?.workExperience?.length ?? 0)}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/80">
                  <span className="text-slate-400">Credentials &amp; Coursework</span>
                  <div className="text-lg font-bold text-emerald-400 mt-1">{totalCredentials}</div>
                </div>
              </div>

              {studentProfile && (
                <div className="pt-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs relative z-10">
                  <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/70 space-y-1.5">
                    <div className="text-slate-400 font-semibold">Technical Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(studentProfile.skills ?? []).length === 0 ? (
                        <span className="text-slate-500">None listed</span>
                      ) : (
                        (studentProfile.skills ?? []).map((sk) => (
                          <span
                            key={sk}
                            className="px-2 py-0.5 rounded bg-indigo-950/70 border border-indigo-700/50 text-indigo-200 font-mono text-[11px]"
                          >
                            {sk}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19]/70 space-y-1.5">
                    <div className="text-slate-400 font-semibold">Career Goals, Roles &amp; Locations</div>
                    <div className="text-slate-200">
                      {studentProfile.careerGoals || 'Set target career goals and roles in Edit Profile.'}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Roles: {(studentProfile.preferredRoles ?? []).join(', ') || '—'} • Locations:{' '}
                      {(studentProfile.preferredLocations ?? []).join(', ') || '—'}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {editingProfile && user && (
              <Card className="border-cyan-500/40">
                <CardContent className="p-5">
                  <form onSubmit={handleSaveCanonicalProfile} className="space-y-4">
                    <div className="text-sm font-bold text-white flex items-center gap-2">
                      <Edit3 className="h-4 w-4 text-cyan-400" />
                      <span>Edit Canonical Profile, Contact Links &amp; Preferences</span>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <Input
                        label="Full Name"
                        value={draft.fullName}
                        onChange={(e) => setDraft({ ...draft, fullName: e.target.value })}
                        required
                      />
                      <Input
                        label="Phone"
                        value={draft.phone}
                        onChange={(e) => setDraft({ ...draft, phone: e.target.value })}
                        placeholder="+91 9876543210"
                      />
                      <Input
                        label="Headline / Bio"
                        value={draft.bio}
                        onChange={(e) => setDraft({ ...draft, bio: e.target.value })}
                        placeholder="AI Systems & Full Stack Engineer"
                      />
                      <Input
                        label="College / University"
                        value={draft.collegeName}
                        onChange={(e) => setDraft({ ...draft, collegeName: e.target.value })}
                        required
                      />
                      <Input
                        label="Degree"
                        value={draft.degree}
                        onChange={(e) => setDraft({ ...draft, degree: e.target.value })}
                        required
                      />
                      <Input
                        label="Branch / Major"
                        value={draft.branch}
                        onChange={(e) => setDraft({ ...draft, branch: e.target.value })}
                        required
                      />
                      <Input
                        label="Graduation Year"
                        type="number"
                        value={draft.graduationYear}
                        onChange={(e) => setDraft({ ...draft, graduationYear: e.target.value })}
                      />
                      <Input
                        label="CGPA (0–10)"
                        type="number"
                        step="0.01"
                        value={draft.cgpa}
                        onChange={(e) => setDraft({ ...draft, cgpa: e.target.value })}
                      />
                      <Input
                        label="Languages Spoken (comma separated)"
                        value={draft.languagesCsv}
                        onChange={(e) => setDraft({ ...draft, languagesCsv: e.target.value })}
                      />
                      <Input
                        label="GitHub URL"
                        value={draft.githubUrl}
                        onChange={(e) => setDraft({ ...draft, githubUrl: e.target.value })}
                        placeholder="https://github.com/username"
                      />
                      <Input
                        label="LinkedIn URL"
                        value={draft.linkedinUrl}
                        onChange={(e) => setDraft({ ...draft, linkedinUrl: e.target.value })}
                        placeholder="https://linkedin.com/in/username"
                      />
                      <Input
                        label="Portfolio URL"
                        value={draft.portfolioUrl}
                        onChange={(e) => setDraft({ ...draft, portfolioUrl: e.target.value })}
                        placeholder="https://portfolio.dev"
                      />
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <Input
                        label="Skills (comma separated)"
                        value={draft.skillsCsv}
                        onChange={(e) => setDraft({ ...draft, skillsCsv: e.target.value })}
                      />
                      <Input
                        label="Interests / Domains (comma separated)"
                        value={draft.interestsCsv}
                        onChange={(e) => setDraft({ ...draft, interestsCsv: e.target.value })}
                      />
                      <Input
                        label="Preferred Roles (comma separated)"
                        value={draft.preferredRolesCsv}
                        onChange={(e) => setDraft({ ...draft, preferredRolesCsv: e.target.value })}
                      />
                      <Input
                        label="Preferred Locations (comma separated)"
                        value={draft.preferredLocationsCsv}
                        onChange={(e) => setDraft({ ...draft, preferredLocationsCsv: e.target.value })}
                      />
                    </div>
                    <Input
                      label="Career Goals Statement"
                      value={draft.careerGoals}
                      onChange={(e) => setDraft({ ...draft, careerGoals: e.target.value })}
                      placeholder="Target Summer 2027 Backend / Applied AI internship building distributed APIs."
                    />
                    <div className="flex justify-end gap-2">
                      <Button type="button" variant="outline" size="sm" onClick={() => setEditingProfile(false)}>
                        Cancel
                      </Button>
                      <Button type="submit" variant="glow" size="sm" isLoading={patchCanonical.isPending}>
                        <Save className="h-4 w-4 mr-1.5" />
                        <span>Save Canonical Passport</span>
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>
            )}

            {user && (
              <Card>
                <CardContent className="p-5 space-y-3">
                  <div className="text-sm font-bold text-white flex items-center gap-2">
                    <Plus className="h-4 w-4 text-cyan-400" />
                    <span>Add Project, Experience, Certification, Coursework or Achievement</span>
                  </div>
                  <form onSubmit={handleAddItem} className="grid grid-cols-1 md:grid-cols-4 gap-3">
                    <select
                      id="passport-category"
                      name="passportCategory"
                      aria-label="Passport record category"
                      value={category}
                      onChange={(e) => setCategory(e.target.value as PassportCategory)}
                      className="h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-xs text-slate-200"
                    >
                      <option value="projects">Project</option>
                      <option value="work_experience">Work / Research Experience</option>
                      <option value="certifications">Certification</option>
                      <option value="coursework">Coursework</option>
                      <option value="verified_achievements">Achievement</option>
                    </select>
                    <Input
                      aria-label="Passport item title"
                      value={itemTitle}
                      onChange={(e) => setItemTitle(e.target.value)}
                      placeholder="Title / Role (e.g. Distributed Task Queue)"
                      required
                    />
                    <Input
                      aria-label="Passport item details"
                      value={itemDetail}
                      onChange={(e) => setItemDetail(e.target.value)}
                      placeholder="Impact, org & measurable details"
                    />
                    <Button type="submit" variant="primary" size="md" isLoading={addItem.isPending}>
                      Save Record
                    </Button>
                  </form>
                </CardContent>
              </Card>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[
                { label: 'Projects', items: passport?.projects ?? [] },
                { label: 'Work & Research Experience', items: passport?.workExperience ?? [] },
                { label: 'Certifications', items: passport?.certifications ?? [] },
                { label: 'Coursework', items: passport?.coursework ?? [] },
                { label: 'Verified Achievements', items: passport?.verifiedAchievements ?? [] },
              ].map((section) => (
                <Card key={section.label}>
                  <CardContent className="p-5 space-y-3">
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      {section.label.includes('Experience') && (
                        <Briefcase className="h-4 w-4 text-cyan-400" />
                      )}
                      <span>{section.label}</span>
                    </h3>
                    {section.items.length === 0 ? (
                      <p className="text-xs text-slate-500">No items added yet.</p>
                    ) : (
                      section.items.map((item, idx) => {
                        const rec = item as Record<string, unknown>;
                        const itemId = typeof rec.id === 'string' ? rec.id : null;
                        return (
                          <div
                            key={itemId ?? idx}
                            className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] text-xs flex items-start justify-between gap-2"
                          >
                            <div className="space-y-1">
                              <div className="font-bold text-white">
                                {String(rec.title || rec.role || 'Passport Item')}
                              </div>
                              <p className="text-slate-300">
                                {String(rec.description || '')}
                              </p>
                            </div>
                            {itemId && user && (
                              <button
                                type="button"
                                onClick={() => void deleteItem.mutate(itemId)}
                                className="p-1 rounded text-slate-500 hover:text-rose-300 hover:bg-rose-950/30 transition"
                                aria-label="Remove Career Passport record"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            )}
                          </div>
                        );
                      })
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>

            {user && (
              <Card>
                <CardContent className="p-5 space-y-4">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="text-sm font-bold text-white flex items-center gap-2">
                      <GraduationCap className="h-4 w-4 text-cyan-400" />
                      <span>Academic Education History</span>
                    </div>
                    <span className="text-[10px] font-mono text-slate-400">
                      University Portal Attestation + Student Academic Records (DigiLocker integration planned post-hackathon)
                    </span>
                  </div>

                  <form onSubmit={handleAddEducation} className="grid grid-cols-1 md:grid-cols-6 gap-2.5">
                    <Input
                      aria-label="Institution name"
                      value={eduInstitution}
                      onChange={(e) => setEduInstitution(e.target.value)}
                      placeholder="Institution (e.g. JNTU Hyderabad)"
                      required
                    />
                    <Input
                      aria-label="Degree"
                      value={eduDegree}
                      onChange={(e) => setEduDegree(e.target.value)}
                      placeholder="Degree (e.g. B.Tech)"
                      required
                    />
                    <Input
                      aria-label="Field of study"
                      value={eduField}
                      onChange={(e) => setEduField(e.target.value)}
                      placeholder="Field (e.g. CSE)"
                      required
                    />
                    <Input
                      aria-label="Start year"
                      value={eduStartYear}
                      onChange={(e) => setEduStartYear(e.target.value)}
                      placeholder="Start Year"
                      required
                    />
                    <Input
                      aria-label="CGPA or percentage"
                      value={eduScore}
                      onChange={(e) => setEduScore(e.target.value)}
                      placeholder="CGPA / % (e.g. 8.9)"
                    />
                    <Button type="submit" variant="primary" size="md" isLoading={addEducation.isPending}>
                      Add Education
                    </Button>
                  </form>

                  <div className="space-y-2">
                    {educationRows.length === 0 ? (
                      <p className="text-xs text-slate-500">No additional education history entries recorded yet.</p>
                    ) : (
                      educationRows.map((ed) => (
                        <div
                          key={ed.id}
                          className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] flex items-center justify-between gap-3 text-xs"
                        >
                          <div>
                            <div className="font-bold text-white">{ed.institution}</div>
                            <div className="text-slate-400">
                              {ed.degree} in {ed.fieldOfStudy} • {ed.startYear}–{ed.endYear ?? 'Present'}
                              {ed.score ? ` • Score: ${ed.score}` : ''}
                            </div>
                          </div>
                          <button
                            type="button"
                            onClick={() => void deleteEducation.mutate(ed.id)}
                            className="p-1.5 rounded text-slate-400 hover:text-rose-300 hover:bg-rose-950/30 transition"
                            aria-label="Delete education entry"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </CardContent>
              </Card>
            )}
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
