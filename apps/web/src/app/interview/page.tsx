'use client';

import React, { useEffect, useRef, useState } from 'react';
import {
  Sparkles,
  CheckCircle2,
  Play,
  Volume2,
  Send,
  Mic,
  MicOff,
  Square,
  RotateCcw,
  Globe,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { useMockStore } from '../../lib/mock-data/mockStore';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  QUERY_KEYS,
  useInterviewSessions,
  useSubmitInterviewResponse,
  useSynthesizeSpeech,
  useTranscribeSpeech,
  useUpdateUserProfile,
} from '@/lib/queries/useOpportunityOs';
import {
  Base64AudioPlayer,
  describeMicrophoneError,
  SarvamAudioRecorder,
} from '@/lib/voice/audioStreamer';
import { useQueryClient } from '@tanstack/react-query';
import type { IndianLanguage, InterviewSessionRecord } from '@opportunity-os/shared-types';

const DIMENSION_LABELS: Array<{ key: string; label: string }> = [
  { key: 'relevance', label: 'Relevance' },
  { key: 'clarity', label: 'Clarity' },
  { key: 'technicalCorrectness', label: 'Technical Correctness' },
  { key: 'completeness', label: 'Completeness' },
  { key: 'communicationQuality', label: 'Communication Quality' },
  { key: 'structure', label: 'Answer Structure' },
];

export default function InterviewPage() {
  const { user, apiClient } = useAuth();
  const { activeLanguage, setActiveLanguage } = useMockStore();
  const qc = useQueryClient();
  const { data: sessions } = useInterviewSessions();
  const synthesizeSpeech = useSynthesizeSpeech();
  const transcribeSpeech = useTranscribeSpeech();
  const submitResponse = useSubmitInterviewResponse();
  const updateProfile = useUpdateUserProfile();

  const [targetRole, setTargetRole] = useState('AI & Backend Engineering Intern');
  const [activeSession, setActiveSession] = useState<InterviewSessionRecord | null>(null);
  const [questionIdx, setQuestionIdx] = useState(0);
  const [answerText, setAnswerText] = useState('');
  const [rawTranscript, setRawTranscript] = useState<string | null>(null);
  const [voiceDurationSeconds, setVoiceDurationSeconds] = useState<number | null>(null);
  const [sttProvider, setSttProvider] = useState<string | null>(null);
  const [detectedSpokenLanguage, setDetectedSpokenLanguage] = useState<string | null>(null);
  const [autoPlayQuestion, setAutoPlayQuestion] = useState(true);

  const [voiceState, setVoiceState] = useState<
    'idle' | 'speaking_question' | 'recording' | 'transcribing' | 'speaking_feedback'
  >('idle');
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [audioLevel, setAudioLevel] = useState(0);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const recorderRef = useRef<SarvamAudioRecorder | null>(null);
  const playerRef = useRef<Base64AudioPlayer | null>(null);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    playerRef.current = new Base64AudioPlayer();
    return () => {
      recorderRef.current?.cancel();
      playerRef.current?.stop();
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
    };
  }, []);

  const currentSession = activeSession ?? (sessions ?? [])[0] ?? null;
  const currentQ = currentSession?.questions?.[questionIdx] ?? null;
  const existingResponse = currentSession?.responses?.find(
    (r) => Number(r.questionIndex) === questionIdx
  );
  const latestFeedback = currentSession?.feedback?.find(
    (f) => Number(f.questionIndex) === questionIdx
  );

  const sessionLang = ((currentSession?.language || activeLanguage || 'en') as IndianLanguage);

  const stopAudioPlayback = () => {
    playerRef.current?.stop();
    setVoiceState((prev) =>
      prev === 'speaking_question' || prev === 'speaking_feedback' ? 'idle' : prev
    );
  };

  const speakText = async (
    text: string,
    lang: IndianLanguage,
    speakingPhase: 'speaking_question' | 'speaking_feedback'
  ) => {
    if (!user || !text.trim()) return;
    stopAudioPlayback();
    setVoiceState(speakingPhase);
    try {
      const tts = await synthesizeSpeech.mutateAsync({ text, language: lang });
      playerRef.current?.play(tts.audioBase64, tts.mimeType, {
        onStart: () => setVoiceState(speakingPhase),
        onEnd: () => setVoiceState((prev) => (prev === speakingPhase ? 'idle' : prev)),
        onError: () => setVoiceState((prev) => (prev === speakingPhase ? 'idle' : prev)),
      });
    } catch {
      setVoiceState('idle');
    }
  };

  const handleStartSession = async () => {
    if (!user) return;
    setErrorMsg(null);
    stopAudioPlayback();
    setBusy(true);
    try {
      const created = await apiClient.createInterviewSession({
        targetRole: targetRole.trim() || 'Software Engineering Intern',
        language: activeLanguage,
      });
      setActiveSession(created);
      setQuestionIdx(0);
      setAnswerText('');
      setRawTranscript(null);
      setVoiceDurationSeconds(null);
      setSttProvider(null);
      setDetectedSpokenLanguage(null);
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.interviewSessions });
      if (autoPlayQuestion && created.questions?.[0]?.question) {
        void speakText(
          created.questions[0].question,
          (created.language || activeLanguage) as IndianLanguage,
          'speaking_question'
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to start interview session.');
    } finally {
      setBusy(false);
    }
  };

  const handleStartRecording = async () => {
    if (!user) {
      setErrorMsg('Sign in to record spoken interview answers.');
      return;
    }
    setErrorMsg(null);
    stopAudioPlayback();
    const recorder = new SarvamAudioRecorder();
    recorderRef.current = recorder;
    setRecordingSeconds(0);
    setAudioLevel(0);

    try {
      await recorder.start((lvl) => setAudioLevel(lvl));
      setVoiceState('recording');
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      timerRef.current = window.setInterval(() => {
        setRecordingSeconds((s) => s + 1);
      }, 1000);
    } catch (err) {
      recorder.cancel();
      recorderRef.current = null;
      setVoiceState('idle');
      setErrorMsg(describeMicrophoneError(err));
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
      setVoiceState('idle');
      return;
    }

    setVoiceState('transcribing');
    setErrorMsg(null);
    try {
      const { blob, durationSeconds } = await recorder.stop();
      if (blob.size < 256) {
        setVoiceState('idle');
        setErrorMsg('Recording was too short. Speak for at least a second or type your answer below.');
        return;
      }
      const stt = await transcribeSpeech.mutateAsync({
        audioBlob: blob,
        language: sessionLang,
        mode: 'transcribe',
      });
      const transcript = (stt.transcript || '').trim();
      if (!transcript) {
        setVoiceState('idle');
        setErrorMsg('Could not transcribe speech clearly. Retry recording or type below.');
        return;
      }
      setRawTranscript(transcript);
      setAnswerText(transcript);
      setVoiceDurationSeconds(durationSeconds);
      setSttProvider(stt.provider);
      setDetectedSpokenLanguage(stt.detectedLanguage);
      setVoiceState('idle');
    } catch (err) {
      setVoiceState('idle');
      setErrorMsg(
        err instanceof Error ? err.message : 'Sarvam AI transcription failed; you may type your answer below.'
      );
    }
  };

  const handleClearSpokenDraft = () => {
    setRawTranscript(null);
    setVoiceDurationSeconds(null);
    setSttProvider(null);
    setDetectedSpokenLanguage(null);
    setAnswerText('');
  };

  const handleSubmitAnswer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user || !currentSession || !answerText.trim()) return;
    setErrorMsg(null);
    stopAudioPlayback();
    setBusy(true);
    const trimmedAnswer = answerText.trim();
    const isVoice = rawTranscript !== null;
    const transcriptEdited = isVoice && rawTranscript.trim() !== trimmedAnswer;
    try {
      const updated = await submitResponse.mutateAsync({
        sessionId: currentSession.id,
        payload: {
          questionIndex: questionIdx,
          answerText: trimmedAnswer,
          inputMode: isVoice ? 'voice' : 'text',
          audioDurationSeconds: isVoice ? voiceDurationSeconds : null,
          transcriptEdited,
          sttProvider: isVoice ? sttProvider : null,
          spokenLanguage: isVoice ? detectedSpokenLanguage || sessionLang : null,
        },
      });
      setActiveSession(updated);
      setAnswerText('');
      setRawTranscript(null);
      setVoiceDurationSeconds(null);
      setSttProvider(null);
      setDetectedSpokenLanguage(null);

      const newFeedback = updated.feedback?.find(
        (f) => Number(f.questionIndex) === questionIdx
      );
      if (autoPlayQuestion && newFeedback?.summary) {
        void speakText(
          String(newFeedback.summary),
          sessionLang,
          'speaking_feedback'
        );
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to evaluate answer.');
    } finally {
      setBusy(false);
    }
  };

  const selectQuestion = (nextIdx: number) => {
    stopAudioPlayback();
    setQuestionIdx(nextIdx);
    setAnswerText('');
    setRawTranscript(null);
    setVoiceDurationSeconds(null);
    setSttProvider(null);
    setDetectedSpokenLanguage(null);
    const qText = currentSession?.questions?.[nextIdx]?.question;
    if (autoPlayQuestion && qText && user) {
      void speakText(qText, sessionLang, 'speaking_question');
    }
  };

  const feedbackDims = (latestFeedback?.dimensions ?? null) as Record<string, number> | null;

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">AI Voice Mock Interviewer</h1>
              <Badge variant="violet">Sarvam STT/TTS + 9-Language Gemini</Badge>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Listen to technical questions aloud, answer via microphone, review your transcript, and receive multi-dimensional rubric feedback.
            </p>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={autoPlayQuestion}
              onChange={(e) => setAutoPlayQuestion(e.target.checked)}
              className="rounded border-slate-600 bg-slate-900 text-violet-500"
            />
            <span>Auto-play spoken prompts</span>
          </label>
        </div>

        {/* Role & 9-Language Selector */}
        <Card>
          <CardContent className="p-4 space-y-3">
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="inline-flex items-center gap-1 text-slate-400 mr-1">
                <Globe className="h-3.5 w-3.5 text-cyan-400" />
                <span>Interview Language:</span>
              </span>
              {APP_CONFIG.SUPPORTED_LANGUAGES.map((lang) => (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => {
                    setActiveLanguage(lang.code as IndianLanguage);
                    if (user) {
                      void updateProfile
                        .mutateAsync({ preferredLanguage: lang.code })
                        .catch(() => undefined);
                    }
                  }}
                  className={`px-2 py-0.5 rounded border transition ${
                    activeLanguage === lang.code
                      ? 'bg-violet-600/30 border-violet-400 text-white'
                      : 'bg-slate-900/70 border-slate-800 text-slate-400 hover:text-white'
                  }`}
                >
                  {lang.native}
                </button>
              ))}
            </div>

            <div className="flex flex-col sm:flex-row gap-3 items-end">
              <div className="flex-1 w-full">
                <Input
                  label="Target Internship / Job Role"
                  value={targetRole}
                  onChange={(e) => setTargetRole(e.target.value)}
                  placeholder="e.g. Python FastAPI Intern"
                />
              </div>
              <Button variant="glow" size="md" disabled={!user} isLoading={busy} onClick={() => void handleStartSession()}>
                <Play className="h-4 w-4 mr-1.5" />
                <span>Start Interview Session</span>
              </Button>
            </div>
          </CardContent>
        </Card>

        {errorMsg && (
          <div role="alert" className="p-3 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{errorMsg}</span>
          </div>
        )}

        {currentSession && currentQ ? (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <Card className="border-slate-800 bg-[#0B0F19]">
                <CardHeader className="flex flex-wrap flex-row items-center justify-between gap-2 border-b border-slate-800">
                  <span className="text-xs font-bold text-white uppercase tracking-wider">
                    Role: {currentSession.targetRole} • {sessionLang.toUpperCase()}
                  </span>
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {currentSession.questions.map((_, idx) => {
                      const answered = currentSession.responses?.some((r) => Number(r.questionIndex) === idx);
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => selectQuestion(idx)}
                          className={`px-2.5 py-1 rounded-lg text-[11px] font-bold border transition ${
                            idx === questionIdx
                              ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200'
                              : answered
                              ? 'bg-emerald-950/40 border-emerald-700/60 text-emerald-300'
                              : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-white'
                          }`}
                        >
                          Q{idx + 1}
                        </button>
                      );
                    })}
                  </div>
                </CardHeader>

                <CardContent className="p-6 space-y-5">
                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] uppercase font-bold text-slate-400">
                        Technical Prompt ({currentQ.difficulty}):
                      </span>
                      {voiceState === 'speaking_question' ? (
                        <Button type="button" variant="outline" size="sm" onClick={stopAudioPlayback}>
                          <Square className="h-3.5 w-3.5 mr-1.5 text-rose-400" />
                          <span>Stop Audio</span>
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={!user}
                          onClick={() =>
                            void speakText(currentQ.question, sessionLang, 'speaking_question')
                          }
                        >
                          <Volume2 className="h-3.5 w-3.5 mr-1.5 text-cyan-400" />
                          <span>Listen to Question</span>
                        </Button>
                      )}
                    </div>
                    <p className="text-base font-bold text-white leading-relaxed">{currentQ.question}</p>
                  </div>

                  {/* Spoken Answer Recording Bar */}
                  <div className="rounded-xl border border-violet-500/35 bg-violet-950/15 p-4 space-y-3">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="space-y-0.5">
                        <div className="text-xs font-bold text-white flex items-center gap-2">
                          <Mic className="h-4 w-4 text-violet-400" />
                          <span>Speak Your Interview Answer</span>
                        </div>
                        <p className="text-[11px] text-slate-400">
                          Record using your microphone, review the Sarvam AI transcription below, edit if needed, and confirm submission.
                        </p>
                      </div>

                      <div className="flex items-center gap-2 shrink-0">
                        {voiceState === 'recording' ? (
                          <Button
                            type="button"
                            variant="primary"
                            size="sm"
                            onClick={() => void handleStopRecording()}
                            className="bg-rose-600 hover:bg-rose-500 border-rose-400"
                          >
                            <MicOff className="h-3.5 w-3.5 mr-1.5" />
                            <span>Stop Recording ({recordingSeconds}s)</span>
                          </Button>
                        ) : (
                          <Button
                            type="button"
                            variant="glow"
                            size="sm"
                            disabled={!user || voiceState === 'transcribing' || busy}
                            onClick={() => void handleStartRecording()}
                          >
                            <Mic className="h-3.5 w-3.5 mr-1.5 text-cyan-300" />
                            <span>{rawTranscript ? 'Re-record Answer' : 'Record Spoken Answer'}</span>
                          </Button>
                        )}
                      </div>
                    </div>

                    {voiceState === 'recording' && (
                      <div className="flex items-center gap-3 text-xs text-rose-300">
                        <span className="h-2.5 w-2.5 rounded-full bg-rose-500 animate-ping" />
                        <span>Recording answer ({recordingSeconds}s)...</span>
                        <div className="flex-1 h-1.5 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className="h-full bg-rose-400 transition-all duration-100"
                            style={{ width: `${Math.round(Math.max(12, audioLevel * 100))}%` }}
                          />
                        </div>
                      </div>
                    )}

                    {voiceState === 'transcribing' && (
                      <div className="flex items-center gap-2 text-xs text-cyan-300">
                        <Loader2 className="h-4 w-4 animate-spin" />
                        <span>Transcribing spoken answer via Sarvam AI ({sessionLang.toUpperCase()})...</span>
                      </div>
                    )}

                    {rawTranscript !== null && (
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] rounded-lg border border-emerald-500/30 bg-emerald-950/20 px-3 py-2 text-emerald-200">
                        <span>
                          Transcribed ({sttProvider || 'sarvam'}) • Duration {voiceDurationSeconds ?? 0}s
                          {rawTranscript.trim() !== answerText.trim() ? ' • Edited before confirmation' : ' • Ready to review & confirm'}
                        </span>
                        <button
                          type="button"
                          onClick={handleClearSpokenDraft}
                          className="inline-flex items-center gap-1 text-slate-300 hover:text-white"
                        >
                          <RotateCcw className="h-3 w-3" />
                          <span>Reset Transcript</span>
                        </button>
                      </div>
                    )}
                  </div>

                  {/* Review / Correct Transcript OR Typed Fallback */}
                  <form onSubmit={handleSubmitAnswer} className="space-y-3">
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <label htmlFor="interview-answer" className="font-semibold">
                        {rawTranscript !== null
                          ? 'Review & Edit Spoken Transcript Before Submitting:'
                          : 'Or Type Your Answer (Accessible Fallback):'}
                      </label>
                      {rawTranscript !== null && (
                        <Badge variant="emerald">Voice Mode</Badge>
                      )}
                    </div>
                    <textarea
                      id="interview-answer"
                      name="interviewAnswer"
                      aria-label="Interview answer"
                      rows={5}
                      value={answerText}
                      onChange={(e) => setAnswerText(e.target.value)}
                      placeholder="Record your answer above, or type your structured answer in your preferred language..."
                      className="w-full rounded-xl border border-slate-800 bg-[#070B14] p-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-violet-500 focus:outline-none"
                      required
                    />
                    <div className="flex flex-wrap items-center gap-3">
                      <Button type="submit" variant="primary" size="md" disabled={!user || !answerText.trim()} isLoading={busy}>
                        <Send className="h-3.5 w-3.5 mr-1.5" />
                        <span>
                          {rawTranscript !== null
                            ? 'Confirm & Submit Spoken Answer'
                            : 'Submit Typed Answer'}
                        </span>
                      </Button>
                    </div>
                  </form>

                  {/* Saved Transcript for Current Question */}
                  {existingResponse && (
                    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5 text-xs space-y-1">
                      <div className="flex items-center justify-between text-[10px] uppercase font-bold text-slate-400">
                        <span>Saved Response ({String(existingResponse.inputMode || 'text')})</span>
                        {existingResponse.audioDurationSeconds != null && (
                          <span>Audio: {String(existingResponse.audioDurationSeconds)}s</span>
                        )}
                      </div>
                      <p className="text-slate-200 leading-relaxed">{String(existingResponse.answerText || '')}</p>
                    </div>
                  )}

                  {/* Evaluation Feedback */}
                  {latestFeedback && (
                    <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-950/20 space-y-4">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold text-emerald-300">
                        <span className="flex items-center gap-1.5">
                          <Sparkles className="h-4 w-4 text-emerald-400" />
                          <span>Evaluation Feedback</span>
                        </span>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              void speakText(
                                String(latestFeedback.summary || ''),
                                sessionLang,
                                'speaking_feedback'
                              )
                            }
                            className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200 font-medium"
                          >
                            <Volume2 className="h-3.5 w-3.5" />
                            <span>Listen to Feedback</span>
                          </button>
                          <Badge variant="emerald">Score: {String(latestFeedback.score)}/100</Badge>
                        </div>
                      </div>
                      <p className="text-xs text-slate-200 leading-relaxed">{String(latestFeedback.summary)}</p>

                      {feedbackDims && (
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                          {DIMENSION_LABELS.map(({ key, label }) => {
                            const val = Number(feedbackDims[key] ?? latestFeedback.score ?? 0);
                            return (
                              <div
                                key={key}
                                className="rounded-lg border border-slate-800 bg-[#080C17] p-2.5 text-[11px] space-y-1"
                              >
                                <div className="flex items-center justify-between text-slate-400">
                                  <span>{label}</span>
                                  <span className="font-bold text-white">{val}%</span>
                                </div>
                                <div className="h-1 rounded-full bg-slate-800 overflow-hidden">
                                  <div
                                    className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                                    style={{ width: `${Math.max(0, Math.min(100, val))}%` }}
                                  />
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      {Array.isArray(latestFeedback.strengths) && latestFeedback.strengths.length > 0 && (
                        <div className="space-y-1">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">
                            Strengths
                          </div>
                          <ul className="list-disc list-inside space-y-1 text-xs text-slate-200">
                            {latestFeedback.strengths.map((item) => (
                              <li key={String(item)}>{String(item)}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {Array.isArray(latestFeedback.improvements) && latestFeedback.improvements.length > 0 && (
                        <div className="space-y-1">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-amber-300">
                            Next Improvements
                          </div>
                          <ul className="list-disc list-inside space-y-1 text-xs text-slate-300">
                            {latestFeedback.improvements.map((item) => (
                              <li key={String(item)}>{String(item)}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      <p className="text-[10px] text-slate-500">
                        Evaluated from your verified transcript across technical accuracy, clarity, completeness, and structure.
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Ideal Evaluation Rubric</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-xs text-slate-300">
                  <ul className="space-y-2">
                    {currentQ.idealPoints.map((pt) => (
                      <li key={pt} className="flex items-start gap-2">
                        <CheckCircle2 className="h-4 w-4 text-cyan-400 shrink-0 mt-0.5" />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>

              <Card className="border-violet-500/20 bg-violet-950/20">
                <CardContent className="p-4 space-y-2 text-xs text-violet-200">
                  <div className="font-bold flex items-center gap-1.5">
                    <Volume2 className="h-4 w-4 text-violet-400" />
                    <span>Session Progress ({currentSession.responses?.length ?? 0}/{currentSession.questions.length})</span>
                  </div>
                  <p className="text-[11px] text-slate-300">
                    Spoken transcripts, input modality, and rubric scores are persisted in PostgreSQL. Overall Score:{' '}
                    {currentSession.overallScore != null ? `${currentSession.overallScore}/100` : 'In progress'}.
                  </p>
                </CardContent>
              </Card>
            </div>
          </div>
        ) : (
          <div className="p-8 rounded-xl border border-slate-800 bg-[#0B0F19] text-center text-xs text-slate-400">
            Click &quot;Start Interview Session&quot; above to generate role-tailored interview questions and answer aloud.
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
