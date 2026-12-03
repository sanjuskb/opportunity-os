'use client';

import React from 'react';
import Link from 'next/link';
import { Building2, FlaskConical, MapPin, ShieldCheck, ArrowRight, Megaphone } from 'lucide-react';
import { DashboardLayout } from '@/components/dashboard/DashboardLayout';
import { Card, CardContent } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { useSandboxCompanies } from '@/lib/queries/useOpportunityOs';

export default function SandboxCompaniesPage() {
  const { data: companies, isLoading, error } = useSandboxCompanies();

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="rounded-2xl border border-violet-500/35 bg-gradient-to-r from-violet-950/35 via-[#0B0F19] to-cyan-950/25 p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2 flex-wrap">
                <Badge variant="cyan">ENVIRONMENT B — CONTROLLED SANDBOX</Badge>
                <span className="text-[11px] font-mono text-amber-300 px-2 py-0.5 rounded bg-amber-950/50 border border-amber-500/30">
                  Fictional Simulation Partners Only • Zero External Contact
                </span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                NexteRaS Controlled Application Sandbox
              </h1>
              <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
                Practice the complete autonomous AI career workflow—Eligibility Audit, Tailored ATS Resume,
                LangGraph M11 Human Approval Gate, and Headless Chromium Autofill—safely on realistic fictional partners.
              </p>
            </div>
            <FlaskConical className="h-12 w-12 text-violet-400 shrink-0" />
          </div>
        </div>

        {error && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
            Unable to load Sandbox companies right now.
          </div>
        )}

        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {[1, 2, 3].map((k) => (
              <div key={k} className="h-72 rounded-2xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {(companies ?? []).map((comp) => (
              <Card key={comp.id} className="border-slate-800 hover:border-violet-500/40 transition flex flex-col">
                <CardContent className="p-6 flex-1 flex flex-col justify-between space-y-5">
                  <div className="space-y-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        {comp.logoSvgUrl ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            src={comp.logoSvgUrl}
                            alt={comp.name}
                            className="h-12 w-12 rounded-xl border border-slate-700 bg-slate-900"
                          />
                        ) : (
                          <div className="h-12 w-12 rounded-xl border border-violet-500/40 bg-violet-950/40 flex items-center justify-center">
                            <Building2 className="h-6 w-6 text-violet-300" />
                          </div>
                        )}
                        <div>
                          <div className="text-[10px] font-mono text-amber-300 uppercase">{comp.simulationBadge}</div>
                          <h2 className="text-base font-bold text-white leading-snug">{comp.name}</h2>
                        </div>
                      </div>
                    </div>

                    <p className="text-xs text-cyan-300 font-medium">{comp.tagline}</p>
                    <p className="text-xs text-slate-400 leading-relaxed">{comp.description}</p>

                    <div className="flex flex-wrap gap-3 text-[11px] text-slate-300">
                      <span className="flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-slate-400" />
                        {comp.headquarters}
                      </span>
                      <span className="flex items-center gap-1 text-emerald-400">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {comp.opportunities.length} Active Simulation Role(s)
                      </span>
                    </div>

                    {comp.hiringAnnouncements.length > 0 && (
                      <div className="rounded-lg border border-slate-800 bg-[#070B12] p-3 space-y-1">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1">
                          <Megaphone className="h-3 w-3 text-violet-400" />
                          <span>Announcements</span>
                        </div>
                        {comp.hiringAnnouncements.map((ann, idx) => (
                          <p key={idx} className="text-[11px] text-slate-300">
                            • {ann}
                          </p>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="pt-3 border-t border-slate-800 flex items-center justify-between gap-2">
                    <Link
                      href={`/sandbox/companies/${comp.slug}`}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-violet-300 hover:text-violet-200"
                    >
                      <span>Open Company Portal</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                    {comp.opportunities[0]?.sourceUrl && (
                      <Link
                        href={comp.opportunities[0].sourceUrl}
                        className="px-3 py-1.5 rounded-lg bg-violet-600/25 border border-violet-500/40 text-[11px] font-semibold text-violet-200 hover:bg-violet-600/40"
                      >
                        Practice Apply
                      </Link>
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
