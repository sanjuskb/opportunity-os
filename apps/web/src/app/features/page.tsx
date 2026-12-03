import React from 'react';
import Link from 'next/link';
import { LandingNavbar } from '../../components/landing/navigation/LandingNavbar';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Mic, Award, FileText, Bot, ShieldCheck, Compass, ArrowRight } from 'lucide-react';

export default function FeaturesPage() {
  const features = [
    {
      title: '9-Language Voice Copilot',
      icon: Mic,
      desc: 'Speak naturally in English, Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Marathi, or Gujarati to explore opportunities and practice interviews.',
      badge: '9 Indic Languages',
    },
    {
      title: 'Verified Career Passport',
      icon: Award,
      desc: 'A digital academic identity persisted in PostgreSQL with university credential attestation, coursework, certifications, and verifiable project evidence.',
      badge: 'Zero Hallucinations',
    },
    {
      title: 'ATS Resume Studio',
      icon: FileText,
      desc: 'Upload PDF or DOCX resumes, inspect deterministic ATS skill alignment, and tailor role-specific PDFs grounded via NLI entailment verification.',
      badge: 'NLI Grounded',
    },
    {
      title: 'Autonomous Agent Shuttles',
      icon: Bot,
      desc: 'LangGraph multi-agent workflows backed by PostgresSaver checkpointing, Playwright preparation, and mandatory human approval before submission.',
      badge: 'HITL Guarded',
    },
    {
      title: 'Explainable Eligibility Pre-checks',
      icon: ShieldCheck,
      desc: 'Never waste time on dead-end applications. Instantly view batch match, degree match, and exact skill gaps before applying.',
      badge: 'Transparent Rubric',
    },
    {
      title: 'Live Web & Company Intelligence',
      icon: Compass,
      desc: 'Aggregating real-world internship listings via Olostep web discovery, Crustdata company enrichment, and Watchtower monitors.',
      badge: 'Olostep + Crustdata',
    },
  ];

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col">
      <LandingNavbar />

      <main className="flex-1 max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-12">
        <div className="text-center space-y-4 max-w-2xl mx-auto">
          <Badge variant="cyan">Platform Capabilities</Badge>
          <h1 className="text-3xl sm:text-5xl font-extrabold text-white">The NexteRaS Feature Suite</h1>
          <p className="text-base text-slate-300">
            A comprehensive operating system designed specifically for the Indian collegiate ecosystem.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-cyan-400">
                    <Icon className="h-6 w-6" />
                  </div>
                  <Badge variant="slate">{f.badge}</Badge>
                </div>
                <h2 className="text-base font-bold text-white">{f.title}</h2>
                <p className="text-xs text-slate-300 leading-relaxed">{f.desc}</p>
              </div>
            );
          })}
        </div>

        <div className="text-center pt-8">
          <Link
            href="/register"
            className="inline-flex items-center justify-center font-medium rounded-lg transition bg-gradient-to-r from-indigo-600 to-cyan-500 hover:from-indigo-500 hover:to-cyan-400 text-white shadow-lg shadow-cyan-500/20 px-5 py-2.5 text-base gap-2.5"
          >
            <span>Get Started Now</span>
            <ArrowRight className="h-4 w-4 ml-1" />
          </Link>
        </div>
      </main>

      <footer className="border-t border-slate-800 py-6 text-center text-xs text-slate-500">
        NexteRaS • AI Career Intelligence &amp; Autonomous Employability System • Apache-2.0
      </footer>
    </div>
  );
}
