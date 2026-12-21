'use client';

import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Check,
  Edit3,
  Globe,
  Loader2,
  Mic,
  MicOff,
  RotateCcw,
  Save,
  Send,
  Sparkles,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import type {
  CanonicalCareerPassport,
  IndianLanguage,
  VoicePassportTurnResponse,
} from '@opportunity-os/shared-types';
import { useAuth } from '@/components/auth/AuthProvider';
import { useMockStore } from '@/lib/mock-data/mockStore';
import { getPassportLabels } from '@/lib/i18n/passportLabels';
import {
  useAddCareerPassportItem,
  useCanonicalCareerPassport,
  usePatchCanonicalCareerPassport,
  useSynthesizeSpeech,
  useTranscribeSpeech,
  useUpdateUserProfile,
  useVoicePassportTurn,
} from '@/lib/queries/useOpportunityOs';
import {
  Base64AudioPlayer,
  describeMicrophoneError,
  SarvamAudioRecorder,
} from '@/lib/voice/audioStreamer';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Card, CardContent } from '@/components/ui/Card';

interface TranscriptTurn {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  language: IndianLanguage;
  audioBase64?: string | null;
  audioMimeType?: string | null;
  clarificationNeeded?: string | null;
  savedToDatabase?: boolean;
}

interface VoicePassportBuilderProps {
  compact?: boolean;
  defaultExpanded?: boolean;
  onPassportUpdated?: (passport: CanonicalCareerPassport) => void;
}

const EDITABLE_STRING_FIELDS = new Set([
  'fullName',
  'collegeName',
  'degree',
  'branch',
  'careerGoals',
  'bio',
  'phone',
  'linkedinUrl',
  'githubUrl',
  'portfolioUrl',
]);

const EDITABLE_NUMBER_FIELDS = new Set([
  'graduationYear',
  'currentAcademicYear',
  'cgpa',
  'activeBacklogs',
  'experienceMonths',
]);

const EDITABLE_LIST_FIELDS = new Set([
  'skills',
  'preferredRoles',
  'preferredLocations',
  'interests',
  'languages',
]);

function formatFieldLabel(key: string): string {
  return key
    .replace(/([A-Z])/g, ' $1')
    .replace(/^./, (c) => c.toUpperCase())
    .trim();
}

export function VoicePassportBuilder({
  compact = false,
  defaultExpanded = false,
  onPassportUpdated,
}: VoicePassportBuilderProps) {
  const { user } = useAuth();
  const { activeLanguage, setActiveLanguage } = useMockStore();
  const { data: canonical } = useCanonicalCareerPassport();
  const updateProfile = useUpdateUserProfile();
  const transcribeSpeech = useTranscribeSpeech();
  const synthesizeSpeech = useSynthesizeSpeech();
  const voiceTurn = useVoicePassportTurn();
  const patchCanonical = usePatchCanonicalCareerPassport();
  const addPassportItem = useAddCareerPassportItem();

  const [expanded, setExpanded] = useState(defaultExpanded);
  const [phase, setPhase] = useState<
    'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking' | 'saving'
  >('idle');
  const [audioLevel, setAudioLevel] = useState(0);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [autoPlaySpeech, setAutoPlaySpeech] = useState(true);
  const [turns, setTurns] = useState<TranscriptTurn[]>([]);
  const [textFallback, setTextFallback] = useState('');
  const [lastTranscriptDraft, setLastTranscriptDraft] = useState<string | null>(null);
  const [pendingUpdates, setPendingUpdates] = useState<Record<string, unknown>>({});
  const [pendingItems, setPendingItems] = useState<Array<Record<string, unknown>>>([]);
  const [editingPending, setEditingPending] = useState(false);
  const [missingFields, setMissingFields] = useState<string[]>(canonical?.missingSections ?? []);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);

  const recorderRef = useRef<SarvamAudioRecorder | null>(null);
  const playerRef = useRef<Base64AudioPlayer | null>(null);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    playerRef.current = new Base64AudioPlayer();
    return () => {
      recorderRef.current?.cancel();
      playerRef.current?.stop();
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (canonical?.missingSections && missingFields.length === 0) {
      setMissingFields(canonical.missingSections);
    }
  }, [canonical?.missingSections, missingFields.length]);

  const labels = useMemo(() => getPassportLabels(activeLanguage), [activeLanguage]);
  const hasPending =
    Object.keys(pendingUpdates).length > 0 || pendingItems.length > 0;

  const stopPlayback = () => {
    playerRef.current?.stop();
    if (phase === 'speaking') {
      setPhase('idle');
    }
  };

  const playAssistantAudio = (audioBase64?: string | null, mimeType?: string | null) => {
    if (!audioBase64 || !autoPlaySpeech || !playerRef.current) return;
    playerRef.current.play(audioBase64, mimeType || 'audio/wav', {
      onStart: () => setPhase('speaking'),
      onEnd: () => setPhase((prev) => (prev === 'speaking' ? 'idle' : prev)),
      onError: () => setPhase((prev) => (prev === 'speaking' ? 'idle' : prev)),
    });
  };

  const handleLanguageSelect = (langCode: IndianLanguage) => {
    setActiveLanguage(langCode);
    if (user) {
      void updateProfile.mutateAsync({ preferredLanguage: langCode }).catch(() => undefined);
    }
  };

  const dispatchTurn = async (
    message: string,
    opts?: {
      confirmPending?: boolean;
      overridePending?: Record<string, unknown>;
      overrideItems?: Array<Record<string, unknown>>;
    }
  ) => {
    if (!user) {
      setErrorNotice('Sign in to build and persist your Career Passport.');
      return;
    }
    setErrorNotice(null);
    setStatusNotice(null);
    stopPlayback();

    const trimmed = message.trim();
    const nextHistory = turns.slice(-10).map((t) => ({ role: t.role, text: t.text }));
    if (trimmed) {
      setTurns((prev) => [
        ...prev,
        {
          id: `u-${Date.now()}`,
          role: 'user',
          text: trimmed,
          language: activeLanguage,
        },
      ]);
    }

    setPhase(opts?.confirmPending ? 'saving' : 'thinking');
    try {
      const res: VoicePassportTurnResponse = await voiceTurn.mutateAsync({
        message: trimmed,
        language: activeLanguage,
        history: nextHistory,
        pendingUpdates: opts?.overridePending ?? pendingUpdates,
        pendingItems: opts?.overrideItems ?? pendingItems,
        confirmPending: Boolean(opts?.confirmPending),
        autoSave: false,
        includeAudio: autoPlaySpeech,
      });

      setPendingUpdates(res.pendingUpdates ?? {});
      setPendingItems(res.pendingItems ?? []);
      setMissingFields(res.missingFields ?? []);
      setEditingPending(false);

      setTurns((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          text: res.assistantReply,
          language: activeLanguage,
          audioBase64: res.audioBase64,
          audioMimeType: res.audioMimeType,
          clarificationNeeded: res.clarificationNeeded,
          savedToDatabase: res.savedToDatabase,
        },
      ]);

      if (res.savedToDatabase) {
        setStatusNotice(
          'Confirmed Career Passport updates persisted to PostgreSQL and synced to embeddings.'
        );
      }
      if (res.canonicalPassport) {
        onPassportUpdated?.(res.canonicalPassport);
      }

      if (res.audioBase64 && autoPlaySpeech) {
        playAssistantAudio(res.audioBase64, res.audioMimeType);
      } else {
        setPhase('idle');
      }
    } catch (err) {
      setPhase('idle');
      setErrorNotice(
        err instanceof Error ? err.message : 'Unable to process voice passport turn.'
      );
    }
  };

  const handleStartVoiceOnboarding = async () => {
    setExpanded(true);
    await dispatchTurn('I want to build or update my Career Passport.');
  };

  const handleStartRecording = async () => {
    if (!user) {
      setErrorNotice('Sign in first to record your voice into Career Passport.');
      return;
    }
    setExpanded(true);
    setErrorNotice(null);
    setStatusNotice(null);
    stopPlayback();

    const recorder = new SarvamAudioRecorder();
    recorderRef.current = recorder;
    setRecordingSeconds(0);
    setAudioLevel(0);

    try {
      await recorder.start((lvl) => setAudioLevel(lvl));
      setPhase('listening');
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      timerRef.current = window.setInterval(() => {
        setRecordingSeconds((s) => s + 1);
      }, 1000);
    } catch (err) {
      recorder.cancel();
      recorderRef.current = null;
      setPhase('idle');
      setErrorNotice(describeMicrophoneError(err));
    }
  };

  const handleStopRecording = async () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    const recorder = recorderRef.current;
    recorderRef.current = null;
    setAudioLevel(0);
    if (!recorder) {
      setPhase('idle');
      return;
    }

    setPhase('transcribing');
    try {
      const { blob } = await recorder.stop();
      if (blob.size < 256) {
        setPhase('idle');
        setErrorNotice('Recording was too short. Hold and speak a full sentence or type below.');
        return;
      }
      const stt = await transcribeSpeech.mutateAsync({
        audioBlob: blob,
        language: activeLanguage,
        mode: 'transcribe',
      });
      const transcript = (stt.transcript || '').trim();
      if (!transcript) {
        setPhase('idle');
        setErrorNotice('Could not hear clear speech. Please retry or use the text input.');
        return;
      }
      setLastTranscriptDraft(transcript);
      await dispatchTurn(transcript);
    } catch (err) {
      setPhase('idle');
      setErrorNotice(
        err instanceof Error ? err.message : 'Speech recognition failed. You can type your details below.'
      );
    }
  };

  const handleConfirmPendingSave = async () => {
    if (!user || !hasPending) return;
    if (!editingPending) {
      await dispatchTurn('Yes, confirm and save these details to my Career Passport.', {
        confirmPending: true,
      });
      return;
    }

    setPhase('saving');
    setErrorNotice(null);
    try {
      if (Object.keys(pendingUpdates).length > 0) {
        const updated = await patchCanonical.mutateAsync({
          ...pendingUpdates,
          preferredLanguage: activeLanguage,
        } as Record<string, unknown>);
        onPassportUpdated?.(updated);
      }
      for (const item of pendingItems) {
        const category = String(item.category || 'projects') as
          | 'projects'
          | 'work_experience'
          | 'certifications'
          | 'coursework'
          | 'verified_achievements';
        const title = String(item.title || '').trim();
        if (title) {
          await addPassportItem.mutateAsync({
            category,
            item: {
              title,
              description: String(item.description || title),
              verifiedSource: 'voice_onboarding',
            },
          });
        }
      }
      setPendingUpdates({});
      setPendingItems([]);
      setEditingPending(false);
      setStatusNotice('Edited Career Passport fields confirmed and saved to PostgreSQL.');
      setTurns((prev) => [
        ...prev,
        {
          id: `saved-${Date.now()}`,
          role: 'assistant',
          text: 'Your reviewed changes are now saved to your Canonical Career Passport.',
          language: activeLanguage,
          savedToDatabase: true,
        },
      ]);
      setPhase('idle');
    } catch (err) {
      setPhase('idle');
      setErrorNotice(err instanceof Error ? err.message : 'Unable to save confirmed fields.');
    }
  };

  const handleDiscardPending = () => {
    setPendingUpdates({});
    setPendingItems([]);
    setEditingPending(false);
    setStatusNotice('Cleared pending draft changes. Speak or type corrections anytime.');
  };

  const handleReplayTurn = async (turn: TranscriptTurn) => {
    if (turn.audioBase64) {
      playAssistantAudio(turn.audioBase64, turn.audioMimeType);
      return;
    }
    try {
      const tts = await synthesizeSpeech.mutateAsync({
        text: turn.text,
        language: turn.language,
      });
      playAssistantAudio(tts.audioBase64, tts.mimeType);
    } catch {
      // Non-fatal replay failure
    }
  };

  const updatePendingField = (key: string, rawValue: string) => {
    setPendingUpdates((prev) => {
      const next = { ...prev };
      if (EDITABLE_NUMBER_FIELDS.has(key)) {
        const parsed = Number(rawValue);
        next[key] = Number.isFinite(parsed) && rawValue.trim() !== '' ? parsed : null;
      } else if (EDITABLE_LIST_FIELDS.has(key)) {
        next[key] = rawValue
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
      } else if (EDITABLE_STRING_FIELDS.has(key) || typeof prev[key] === 'string') {
        next[key] = rawValue;
      } else {
        next[key] = rawValue;
      }
      return next;
    });
  };

  const completeness = canonical?.completenessScore ?? 0;

  return (
    <Card className="border-violet-500/35 bg-gradient-to-br from-[#0F1328] via-[#0B0F19] to-[#080C17] shadow-xl">
      <CardContent className={compact ? 'p-4 sm:p-5 space-y-4' : 'p-5 sm:p-6 space-y-5'}>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <Sparkles className="h-4 w-4 text-violet-400" />
              <h2 className="text-base sm:text-lg font-extrabold text-white">
                {labels.voiceBuilderTitle}
              </h2>
              <Badge variant="violet">Sarvam AI + Gemini</Badge>
              <Badge variant={completeness >= 75 ? 'emerald' : 'amber'}>
                {completeness}% {labels.completeLabel}
              </Badge>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">{labels.voiceBuilderSubtitle}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {phase === 'speaking' ? (
              <Button type="button" variant="outline" size="sm" onClick={stopPlayback}>
                <Square className="h-3.5 w-3.5 mr-1.5 text-rose-400" />
                <span>Stop Audio</span>
              </Button>
            ) : (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setAutoPlaySpeech((v) => !v)}
                aria-label={autoPlaySpeech ? 'Mute spoken responses' : 'Enable spoken responses'}
              >
                {autoPlaySpeech ? (
                  <Volume2 className="h-3.5 w-3.5 mr-1.5 text-cyan-400" />
                ) : (
                  <VolumeX className="h-3.5 w-3.5 mr-1.5 text-slate-400" />
                )}
                <span>{autoPlaySpeech ? 'Voice Replies On' : 'Voice Replies Muted'}</span>
              </Button>
            )}

            {phase === 'listening' ? (
              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() => void handleStopRecording()}
                className="bg-rose-600 hover:bg-rose-500 border-rose-400"
              >
                <MicOff className="h-3.5 w-3.5 mr-1.5" />
                <span>Stop &amp; Send ({recordingSeconds}s)</span>
              </Button>
            ) : (
              <Button
                type="button"
                variant="glow"
                size="sm"
                disabled={phase === 'transcribing' || phase === 'thinking' || phase === 'saving'}
                onClick={() => {
                  if (turns.length === 0) {
                    void handleStartVoiceOnboarding();
                  } else {
                    void handleStartRecording();
                  }
                }}
              >
                <Mic className="h-3.5 w-3.5 mr-1.5 text-cyan-300" />
                <span>{turns.length === 0 ? labels.startVoiceOnboarding : 'Speak Next Answer'}</span>
              </Button>
            )}

            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="px-2.5 py-1.5 rounded-lg text-[11px] font-medium border border-slate-700 text-slate-300 hover:text-white hover:border-slate-500 transition"
            >
              {expanded ? 'Hide Workspace' : 'Open Builder'}
            </button>
          </div>
        </div>

        {/* 9-Language Bar + Progress */}
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center gap-1 text-slate-400 mr-1">
                <Globe className="h-3.5 w-3.5 text-cyan-400" />
                <span>{labels.viewingInLabel}:</span>
              </span>
              {APP_CONFIG.SUPPORTED_LANGUAGES.map((lang) => (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => handleLanguageSelect(lang.code as IndianLanguage)}
                  className={`px-2 py-0.5 rounded text-[11px] font-medium border transition ${
                    activeLanguage === lang.code
                      ? 'bg-violet-600/30 border-violet-400 text-white'
                      : 'bg-slate-900/70 border-slate-800 text-slate-400 hover:text-white'
                  }`}
                >
                  {lang.native}
                </button>
              ))}
            </div>
          </div>

          <div className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-violet-500 via-cyan-400 to-emerald-400 transition-all duration-300"
              style={{ width: `${Math.min(100, Math.max(4, completeness))}%` }}
            />
          </div>
          {missingFields.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
              <span>Remaining:</span>
              {missingFields.map((field) => (
                <span
                  key={field}
                  className="px-2 py-0.5 rounded-md bg-slate-900/90 border border-slate-800 text-amber-300 font-mono text-[10px]"
                >
                  {field}
                </span>
              ))}
            </div>
          )}
        </div>

        {(expanded || turns.length > 0 || hasPending || phase !== 'idle') && (
          <div className="space-y-4 pt-2 border-t border-slate-800/80">
            {/* Live Mic / Processing Status */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#070B14] px-4 py-3">
              <div className="flex items-center gap-3">
                {phase === 'listening' ? (
                  <>
                    <span className="relative flex h-3 w-3">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
                      <span className="relative inline-flex rounded-full h-3 w-3 bg-rose-500" />
                    </span>
                    <span className="text-xs font-semibold text-rose-300">
                      Listening in {activeLanguage.toUpperCase()} ({recordingSeconds}s) — speak naturally (multi-field answers supported)
                    </span>
                  </>
                ) : phase === 'transcribing' || phase === 'thinking' || phase === 'saving' ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />
                    <span className="text-xs font-medium text-cyan-200">
                      {phase === 'transcribing'
                        ? 'Transcribing speech via Sarvam AI...'
                        : phase === 'saving'
                        ? 'Saving confirmed passport updates to PostgreSQL...'
                        : 'Extracting structured passport fields...'}
                    </span>
                  </>
                ) : phase === 'speaking' ? (
                  <>
                    <Volume2 className="h-4 w-4 text-emerald-400 animate-pulse" />
                    <span className="text-xs font-medium text-emerald-300">
                      Playing spoken response ({activeLanguage.toUpperCase()})...
                    </span>
                  </>
                ) : (
                  <span className="text-xs text-slate-400">
                    Tap the microphone to answer or correct any detail (e.g. &quot;I study second-year B.Tech CSE at BVRIT with CGPA 8.7 and Python&quot;).
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {phase === 'listening' && (
                  <div className="w-24 h-2 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full bg-emerald-400 transition-all duration-100"
                      style={{ width: `${Math.round(Math.max(10, audioLevel * 100))}%` }}
                    />
                  </div>
                )}
                {phase !== 'listening' ? (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={phase === 'transcribing' || phase === 'thinking' || phase === 'saving'}
                    onClick={() => void handleStartRecording()}
                  >
                    <Mic className="h-3.5 w-3.5 mr-1 text-cyan-400" />
                    <span>Record</span>
                  </Button>
                ) : (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => void handleStopRecording()}
                    className="border-rose-500/60 text-rose-200"
                  >
                    <MicOff className="h-3.5 w-3.5 mr-1" />
                    <span>Finish</span>
                  </Button>
                )}
              </div>
            </div>

            {lastTranscriptDraft && (
              <div className="text-[11px] text-slate-400 flex items-center justify-between gap-2 px-1">
                <span>
                  Last captured speech: <strong className="text-slate-200">{lastTranscriptDraft}</strong>
                </span>
                <button
                  type="button"
                  onClick={() => setTextFallback(lastTranscriptDraft)}
                  className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 shrink-0"
                >
                  <RotateCcw className="h-3 w-3" />
                  <span>Edit &amp; Retry</span>
                </button>
              </div>
            )}

            {errorNotice && (
              <div
                role="alert"
                className="p-3 rounded-xl border border-amber-500/40 bg-amber-950/30 text-xs text-amber-200"
              >
                {errorNotice}
              </div>
            )}

            {statusNotice && (
              <div className="p-3 rounded-xl border border-emerald-500/40 bg-emerald-950/30 text-xs text-emerald-200 flex items-center gap-2">
                <Check className="h-4 w-4 text-emerald-400 shrink-0" />
                <span>{statusNotice}</span>
              </div>
            )}

            {/* Confirmation & Inline Review Card before DB Persistence */}
            {hasPending && (
              <div className="rounded-xl border border-cyan-500/45 bg-cyan-950/20 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-cyan-200 uppercase tracking-wider">
                      Ready to Confirm &amp; Save to Career Passport
                    </div>
                    <p className="text-[11px] text-slate-300">
                      Review these extracted fields or say &quot;Yes, save it&quot; / edit any value before saving to PostgreSQL.
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setEditingPending((v) => !v)}
                    >
                      <Edit3 className="h-3.5 w-3.5 mr-1" />
                      <span>{editingPending ? 'Done Editing' : 'Edit Fields'}</span>
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleDiscardPending}
                    >
                      <span>Retry / Discard</span>
                    </Button>
                    <Button
                      type="button"
                      variant="glow"
                      size="sm"
                      disabled={phase === 'saving'}
                      onClick={() => void handleConfirmPendingSave()}
                    >
                      <Save className="h-3.5 w-3.5 mr-1" />
                      <span>Confirm &amp; Save</span>
                    </Button>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
                  {Object.entries(pendingUpdates).map(([key, value]) => {
                    const displayVal = Array.isArray(value)
                      ? value.join(', ')
                      : value == null
                      ? ''
                      : String(value);
                    return (
                      <div
                        key={key}
                        className="rounded-lg border border-slate-800 bg-[#080C17] p-2.5 space-y-1"
                      >
                        <div className="text-[10px] uppercase font-semibold text-slate-400">
                          {formatFieldLabel(key)}
                        </div>
                        {editingPending ? (
                          <input
                            type="text"
                            value={displayVal}
                            onChange={(e) => updatePendingField(key, e.target.value)}
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-white focus:border-cyan-400 focus:outline-none"
                          />
                        ) : (
                          <div className="font-semibold text-white break-words">{displayVal || '—'}</div>
                        )}
                      </div>
                    );
                  })}
                </div>

                {pendingItems.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-[10px] uppercase font-semibold text-slate-400">
                      Captured Projects / Experience / Certifications
                    </div>
                    {pendingItems.map((item, idx) => (
                      <div
                        key={`${String(item.title)}-${idx}`}
                        className="rounded-lg border border-slate-800 bg-[#080C17] px-3 py-2 text-xs text-slate-200 flex items-center justify-between gap-2"
                      >
                        <span>
                          <strong className="text-white">{String(item.title)}</strong>{' '}
                          <span className="text-slate-400">({String(item.category || 'projects')})</span>
                          {item.description ? ` — ${String(item.description)}` : ''}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Conversation Transcript */}
            {turns.length > 0 && (
              <div className="max-h-64 overflow-y-auto space-y-2.5 pr-1">
                {turns.map((turn) => (
                  <div
                    key={turn.id}
                    className={`rounded-xl border p-3 text-xs space-y-1.5 ${
                      turn.role === 'user'
                        ? 'ml-6 border-violet-500/30 bg-violet-950/25 text-slate-100'
                        : 'mr-6 border-slate-800 bg-[#070B14] text-slate-200'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                        {turn.role === 'user' ? 'You' : 'Career Passport Assistant'} •{' '}
                        {turn.language.toUpperCase()}
                        {turn.savedToDatabase ? ' • SAVED' : ''}
                      </span>
                      {turn.role === 'assistant' && (
                        <button
                          type="button"
                          onClick={() => void handleReplayTurn(turn)}
                          className="text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1 text-[10px]"
                        >
                          <Volume2 className="h-3 w-3" />
                          <span>Listen</span>
                        </button>
                      )}
                    </div>
                    <p className="leading-relaxed whitespace-pre-wrap">{turn.text}</p>
                    {turn.clarificationNeeded && (
                      <p className="text-[11px] text-amber-300">
                        Clarification requested: {turn.clarificationNeeded}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Accessible Text Fallback */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!textFallback.trim()) return;
                const msg = textFallback.trim();
                setTextFallback('');
                void dispatchTurn(msg);
              }}
              className="flex flex-col sm:flex-row gap-2"
            >
              <input
                type="text"
                aria-label="Type a Career Passport response or correction"
                value={textFallback}
                onChange={(e) => setTextFallback(e.target.value)}
                placeholder="Type instead if mic is unavailable (e.g. 'My name is Priya Sharma, 2nd year B.Tech CSE at BVRIT, skills Python and SQL')..."
                className="flex-1 rounded-xl border border-slate-800 bg-[#070B14] px-3.5 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
              />
              <Button
                type="submit"
                variant="primary"
                size="sm"
                disabled={!textFallback.trim() || phase === 'thinking' || phase === 'saving'}
              >
                <Send className="h-3.5 w-3.5 mr-1.5" />
                <span>Send</span>
              </Button>
            </form>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
