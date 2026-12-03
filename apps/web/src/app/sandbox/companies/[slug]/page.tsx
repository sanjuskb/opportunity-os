'use client';

import React, { use } from 'react';
import Link from 'next/link';
import { ArrowLeft, ArrowRight, Building2, Calendar, FlaskConical, MapPin, ShieldCheck } from 'lucide-react';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { useSandboxCompany } from '@/lib/queries/useOpportunityOs';

export default function SandboxCompanyDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { data: company, isLoading, error } = useSandboxCompany(slug);

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <Link href="/sandbox/companies" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white">
          <ArrowLeft className="h-4 w-4" />
          <span>Back to Sandbox Partners</span>
        </Link>

        {isLoading ? (
          <div className="h-56 rounded-2xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : error || !company ? (
          <div className="p-8 rounded-2xl border border-slate-800 bg-[#0B0F19] text-center text-xs text-slate-400">
            Sandbox company portal not found.
          </div>
        ) : (
          <>
            <div className="rounded-2xl border border-violet-500/35 bg-[#0D1322] p-6 sm:p-8 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                  {company.logoSvgUrl && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={company.logoSvgUrl}
                      alt={company.name}
                      className="h-16 w-16 rounded-2xl border border-violet-500/40 bg-slate-900"
                    />
                  )}
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant="cyan">{company.simulationBadge}</Badge>
                      <span className="text-xs font-mono text-slate-400">{company.industry}</span>
                    </div>
                    <h1 className="text-2xl font-black text-white">{company.name}</h1>
                    <p className="text-xs text-slate-400 flex items-center gap-1.5">
                      <MapPin className="h-3.5 w-3.5" />
                      <span>{company.headquarters}</span>
                    </p>
                  </div>
                </div>
                <FlaskConical className="h-8 w-8 text-violet-400" />
              </div>

              <p className="text-sm text-slate-300 leading-relaxed">{company.description}</p>
            </div>

            <div className="space-y-4">
              <h2 className="text-lg font-bold text-white flex items-center gap-2">
                <Building2 className="h-4 w-4 text-violet-400" />
                <span>Simulated Open Internships ({company.opportunities.length})</span>
              </h2>

              {company.opportunities.map((opp) => (
                <Card key={opp.id} className="border-slate-800 hover:border-violet-500/40 transition">
                  <CardContent className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                    <div className="space-y-2 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-base font-bold text-white">{opp.title}</span>
                        <Badge variant="emerald">Playwright Sandbox Ready</Badge>
                      </div>
                      <p className="text-xs text-slate-300">{opp.description}</p>
                      <div className="flex flex-wrap gap-3 text-xs text-slate-400">
                        <span>{opp.location}</span>
                        {opp.stipendOrSalary && <span className="text-emerald-400 font-semibold">{opp.stipendOrSalary}</span>}
                        {opp.deadline && (
                          <span className="flex items-center gap-1 text-amber-400">
                            <Calendar className="h-3.5 w-3.5" />
                            Deadline {new Date(opp.deadline).toLocaleDateString()}
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {opp.requiredSkills.map((sk) => (
                          <span key={sk} className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-900 border border-slate-800 text-cyan-300">
                            {sk}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <Link
                        href={`/opportunities/${opp.id}`}
                        className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-700 text-xs font-semibold text-slate-200 hover:text-white"
                      >
                        <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" />
                        <span>Run LangGraph Pipeline</span>
                      </Link>
                      <Link
                        href={opp.sourceUrl}
                        className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white"
                      >
                        <span>Open Application Form</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
