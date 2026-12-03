import React from 'react';
import Link from 'next/link';
import { ArrowLeft, Compass, Home } from 'lucide-react';
import { LandingNavbar } from '../components/landing/navigation/LandingNavbar';

export default function NotFound() {
  return (
    <div className="min-h-screen bg-[#080B10] text-slate-100 flex flex-col">
      <LandingNavbar />

      <main className="flex-1 flex items-center justify-center px-4 pt-24 pb-16">
        <div className="max-w-lg w-full rounded-2xl border border-white/[0.09] bg-[#0C111C] p-8 text-center space-y-6 shadow-2xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-mono text-cyan-300">
            <span>HTTP 404</span>
            <span>•</span>
            <span>Route Not Found</span>
          </div>

          <div className="space-y-2">
            <h1 className="font-serif text-3xl sm:text-4xl text-white">
              This page could not be found.
            </h1>
            <p className="text-sm text-slate-400 leading-relaxed">
              The route you requested does not exist on NexteRaS. Return to the main ecosystem overview or explore live verified opportunities.
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-400 to-sky-400 text-slate-950 font-semibold px-5 py-2.5 text-sm hover:opacity-95 transition"
            >
              <Home className="h-4 w-4" />
              <span>Return Home</span>
            </Link>
            <Link
              href="/opportunities"
              prefetch={false}
              className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] hover:bg-white/[0.08] text-slate-200 font-medium px-5 py-2.5 text-sm transition"
            >
              <Compass className="h-4 w-4 text-cyan-400" />
              <span>Explore Opportunities</span>
            </Link>
          </div>

          <div className="pt-2">
            <Link
              href="/overview"
              prefetch={false}
              className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-cyan-300 transition"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Go to Student Workspace</span>
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
