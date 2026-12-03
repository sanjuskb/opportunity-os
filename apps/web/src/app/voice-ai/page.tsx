'use client';

import React from 'react';
import Link from 'next/link';
import { Mic, Volume2, Sparkles, Clock } from 'lucide-react';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { LandingNavbar } from '../../components/landing/navigation/LandingNavbar';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { VoiceDrawer } from '../../components/dashboard/VoiceDrawer';
import { useMockStore } from '../../lib/mock-data/mockStore';
import { useAuth } from '@/components/auth/AuthProvider';
import { useConversations, useVoiceSessions } from '@/lib/queries/useOpportunityOs';

export default function VoiceAiPage() {
  const { user } = useAuth();
  const { setIsVoiceAssistantOpen, setActiveLanguage } = useMockStore();
  const { data: sessions } = useVoiceSessions();
  const { data: conversations } = useConversations();

  return (
    <div className="min-h-screen bg-[#090D16] text-white flex flex-col">
      <LandingNavbar />

      <main className="flex-1 max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-12 w-full">
        <div className="text-center space-y-4 max-w-2xl mx-auto">
          <Badge variant="violet">Gemini Live Audio • 9 Indian Languages</Badge>
          <h1 className="text-3xl sm:text-5xl font-extrabold text-white">Indic Voice Intelligence</h1>
          <p className="text-base text-slate-300">
            Speak naturally in your preferred regional language to discover live verified internships, check eligibility, and practice interviews.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-3 gap-4">
          {APP_CONFIG.SUPPORTED_LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={() => {
                setActiveLanguage(l.code as typeof APP_CONFIG.DEFAULT_LANGUAGE);
                setIsVoiceAssistantOpen(true);
              }}
              className="text-left rounded-xl border border-slate-800 bg-[#0D1322] p-5 space-y-2 hover:border-violet-500/50 transition"
            >
              <div className="flex items-center justify-between">
                <Volume2 className="h-5 w-5 text-violet-400" />
                <span className="font-mono text-xs text-slate-400 uppercase">{l.code}</span>
              </div>
              <div className="text-base font-bold text-white">{l.name}</div>
              <div className="text-xs text-slate-400 font-medium">{l.native}</div>
            </button>
          ))}
        </div>

        <div className="p-8 rounded-2xl border border-violet-500/30 bg-gradient-to-r from-violet-950/30 to-[#0B0F19] text-center space-y-4">
          <h2 className="text-xl font-bold text-white">Launch Bidirectional Voice Copilot</h2>
          <p className="text-xs text-slate-300 max-w-md mx-auto">
            Connect directly to the real-time Gemini Live WebSocket gateway or ask grounded career questions below.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <Button variant="glow" size="md" onClick={() => setIsVoiceAssistantOpen(true)}>
              <Mic className="h-4 w-4 mr-2" />
              <span>Open Live Voice Copilot</span>
            </Button>
            {user && (
              <Link href="/overview">
                <Button variant="outline" size="md">
                  <Sparkles className="h-4 w-4 mr-2 text-cyan-400" />
                  <span>Go to Student Dashboard</span>
                </Button>
              </Link>
            )}
          </div>
        </div>

        {user && (sessions ?? []).length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Clock className="h-4 w-4 text-cyan-400" />
              <span>Recent Voice Copilot Sessions ({sessions?.length})</span>
            </div>
            <div className="space-y-2">
              {(sessions ?? []).slice(0, 5).map((s) => (
                <div key={s.id} className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19] text-xs space-y-1">
                  <div className="flex items-center justify-between text-slate-400">
                    <span className="font-mono uppercase text-violet-300">{s.detectedLanguage} • {s.status}</span>
                    <span>{s.createdAt ? new Date(s.createdAt).toLocaleString() : ''}</span>
                  </div>
                  <p className="text-slate-200 line-clamp-2 whitespace-pre-wrap">
                    {s.transcript || 'Audio session logged.'}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {user && (conversations ?? []).length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-[#0D1322] p-6 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Sparkles className="h-4 w-4 text-violet-400" />
              <span>Recent AI Copilot Conversations ({conversations?.length})</span>
            </div>
            <div className="space-y-2">
              {(conversations ?? []).slice(0, 5).map((c) => (
                <div key={c.id} className="p-3 rounded-xl border border-slate-800 bg-[#0B0F19] text-xs flex items-center justify-between gap-3">
                  <span className="text-slate-200 font-medium truncate">{c.title}</span>
                  <span className="text-slate-400 shrink-0">{c.createdAt ? new Date(c.createdAt).toLocaleString() : ''}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>

      <VoiceDrawer />

      <footer className="border-t border-slate-800 py-6 text-center text-xs text-slate-500">
        NexteRaS • AI Career Intelligence &amp; Autonomous Employability System • Apache-2.0
      </footer>
    </div>
  );
}
