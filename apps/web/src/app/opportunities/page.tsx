'use client';

import React, { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useQueryClient } from '@tanstack/react-query';
import {
  Search,
  Bookmark,
  Sparkles,
  MapPin,
  Building2,
  Calendar,
  ArrowRight,
  CheckCircle2,
  Globe,
  ExternalLink,
  FlaskConical,
  Activity,
  ShieldCheck,
  AlertTriangle,
  XCircle,
  Radio,
} from 'lucide-react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { useAuth } from '@/components/auth/AuthProvider';
import { trackEvent } from '@/lib/observability/posthog';
import {
  QUERY_KEYS,
  useApplications,
  useCanonicalCareerPassport,
  useCreateApplication,
  useDiscoverOpportunities,
  useOlostepControlStatus,
  useOlostepMetrics,
  useOpportunities,
  useSavedOpportunities,
  useStartOlostepManualRun,
  useCancelOlostepManualRun,
  useToggleSaveOpportunity,
  useUserProfile,
} from '@/lib/queries/useOpportunityOs';
import type {
  ApiOpportunity,
  OpportunityDiscoveryMetadata,
} from '@opportunity-os/shared-types';

export default function OpportunitiesPage() {
  const qc = useQueryClient();
  const { user, apiClient } = useAuth();
  const [environmentFilter, setEnvironmentFilter] = useState<'real' | 'simulation' | 'all'>('real');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedType, setSelectedType] = useState<string>('all');
  const [selectedState, setSelectedState] = useState<string>('');
  const [selectedCity, setSelectedCity] = useState<string>('');
  const [selectedWorkMode, setSelectedWorkMode] = useState<string>('all');
  const [semanticHits, setSemanticHits] = useState<ApiOpportunity[] | null>(null);
  const [discoveryMeta, setDiscoveryMeta] = useState<OpportunityDiscoveryMetadata | null>(null);
  const [searchFallbackError, setSearchFallbackError] = useState<string | null>(null);
  const [extraOpportunities, setExtraOpportunities] = useState<ApiOpportunity[]>([]);
  const [extraNextCursor, setExtraNextCursor] = useState<string | null>(null);
  const [extraHasMore, setExtraHasMore] = useState<boolean | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [confirmLiveFetchOpen, setConfirmLiveFetchOpen] = useState(false);
  const [controlNotice, setControlNotice] = useState<string | null>(null);
  const [controlError, setControlError] = useState<string | null>(null);
  const prevOlostepStatusRef = useRef<string | undefined>(undefined);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const envParam = new URLSearchParams(window.location.search).get('environment');
    if (envParam === 'simulation' || envParam === 'real' || envParam === 'all') {
      setEnvironmentFilter(envParam);
    }
  }, []);

  const { data: oppPage, isLoading, error } = useOpportunities({
    limit: 60,
    environment: environmentFilter,
    country: 'India',
    state: selectedState || undefined,
    city: selectedCity || undefined,
    workMode:
      selectedWorkMode !== 'all'
        ? (selectedWorkMode as 'onsite' | 'hybrid' | 'remote')
        : undefined,
  });
  const { data: canonicalPassport } = useCanonicalCareerPassport();
  const studentProfile = canonicalPassport?.studentProfile;
  const { data: userProfile } = useUserProfile();
  const isAdmin = userProfile?.userRole === 'admin';
  const { data: savedRows } = useSavedOpportunities();
  const { data: applications } = useApplications();
  const { data: olostepControl, error: olostepControlError } = useOlostepControlStatus(isAdmin);
  const { data: olostepMetrics } = useOlostepMetrics(isAdmin);
  const startOlostepRun = useStartOlostepManualRun();
  const cancelOlostepRun = useCancelOlostepManualRun();
  const discoverMutation = useDiscoverOpportunities();
  const toggleSave = useToggleSaveOpportunity();
  const createApp = useCreateApplication();

  useEffect(() => {
    setExtraOpportunities([]);
    setExtraNextCursor(null);
    setExtraHasMore(null);
  }, [environmentFilter, selectedState, selectedCity, selectedWorkMode]);

  const mergedCatalogItems = React.useMemo(() => {
    const baseItems = oppPage?.items ?? [];
    if (extraOpportunities.length === 0) return baseItems;
    const seen = new Set(baseItems.map((o) => o.id));
    const combined = [...baseItems];
    for (const item of extraOpportunities) {
      if (!seen.has(item.id)) {
        seen.add(item.id);
        combined.push(item);
      }
    }
    return combined;
  }, [oppPage?.items, extraOpportunities]);

  const opportunities = semanticHits ?? mergedCatalogItems;
  const activeCursor = extraNextCursor ?? oppPage?.nextCursor ?? null;
  const hasMoreCatalog =
    semanticHits === null &&
    Boolean(activeCursor) &&
    (extraHasMore !== null ? extraHasMore : Boolean(oppPage?.hasMore));

  const handleLoadMore = async () => {
    if (!activeCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const nextPage = await apiClient.listOpportunities({
        cursor: activeCursor,
        limit: 60,
        environment: environmentFilter,
        country: 'India',
        state: selectedState || undefined,
        city: selectedCity || undefined,
        workMode:
          selectedWorkMode !== 'all'
            ? (selectedWorkMode as 'onsite' | 'hybrid' | 'remote')
            : undefined,
      });
      setExtraOpportunities((prev) => [...prev, ...nextPage.items]);
      setExtraNextCursor(nextPage.nextCursor ?? null);
      setExtraHasMore(nextPage.hasMore);
    } finally {
      setLoadingMore(false);
    }
  };
  const savedSet = new Set((savedRows ?? []).map((r) => r.id));
  const appliedSet = new Set((applications ?? []).map((a) => a.opportunityId));

  const filteredOpportunities = opportunities.filter((opp) => {
    const oppEnv = opp.opportunityEnvironment === 'simulation' || opp.isSimulated ? 'simulation' : 'real';
    if (environmentFilter !== 'all' && oppEnv !== environmentFilter) {
      return false;
    }
    const q = searchQuery.trim().toLowerCase();
    const matchesSearch =
      semanticHits !== null ||
      !q ||
      opp.title.toLowerCase().includes(q) ||
      opp.organization.toLowerCase().includes(q) ||
      opp.location.toLowerCase().includes(q) ||
      opp.requiredSkills.some((sk) => sk.toLowerCase().includes(q));
    const matchesType = selectedType === 'all' || opp.type === selectedType;
    const loc = `${opp.location} ${opp.city ?? ''} ${opp.state ?? ''}`.toLowerCase();
    const selCity = selectedCity.trim().toLowerCase();
    const matchesCity =
      !selCity ||
      (selCity === 'bengaluru'
        ? loc.includes('bengaluru') || loc.includes('bangalore')
        : loc.includes(selCity));
    const matchesMode =
      selectedWorkMode === 'all' ||
      opp.workMode === selectedWorkMode ||
      loc.includes(selectedWorkMode);
    return matchesSearch && matchesType && matchesCity && matchesMode;
  });

  const handleHybridSearch = async () => {
    const q = searchQuery.trim();
    if (q.length < 2) {
      setSemanticHits(null);
      setDiscoveryMeta(null);
      setSearchFallbackError(null);
      return;
    }
    setSearchFallbackError(null);
    try {
      const res = await discoverMutation.mutateAsync({
        query: q,
        type: selectedType !== 'all' ? selectedType : undefined,
        environment: environmentFilter,
        country: 'India',
        state: selectedState || undefined,
        city: selectedCity || undefined,
        workMode:
          selectedWorkMode !== 'all'
            ? (selectedWorkMode as 'onsite' | 'hybrid' | 'remote')
            : undefined,
        limit: 25,
      });
      setSemanticHits(res.items);
      setDiscoveryMeta(res.discoveryMetadata ?? null);
      trackEvent('opportunity_search_performed', {
        mode: res.discoveryMetadata?.pipelineMode ?? 'semantic',
        environmentFilter,
        resultsCount: res.items.length,
        hasState: Boolean(selectedState),
        hasCity: Boolean(selectedCity),
      });
    } catch (err) {
      setSemanticHits(null);
      setDiscoveryMeta(null);
      setSearchFallbackError(
        err instanceof Error
          ? `Semantic discovery unavailable (${err.message}); showing basic catalog filter instead.`
          : 'Semantic discovery unavailable; showing basic catalog filter instead.'
      );
    }
  };

  const buildDefaultResearchQuery = () => {
    const custom = searchQuery.trim();
    if (custom.length >= 2) return custom;
    const skillHints = (studentProfile?.skills ?? []).slice(0, 2).join(' ');
    const cityHint = selectedCity || (studentProfile?.preferredLocations?.[0] ?? '');
    return `${skillHints || 'software AI'} engineering ${selectedType !== 'all' ? selectedType : 'internship'} ${cityHint} India 2026`.replace(
      /\s+/g,
      ' '
    );
  };

  useEffect(() => {
    const curr = olostepControl?.status;
    const prev = prevOlostepStatusRef.current;
    prevOlostepStatusRef.current = curr;
    if ((prev === 'QUEUED' || prev === 'RUNNING') && curr === 'OFF') {
      void qc.invalidateQueries({ queryKey: ['opportunities'] });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepMetrics });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.analyticsOverview });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companies });
    }
  }, [olostepControl?.status, qc]);

  const isOlostepActive =
    olostepControl?.status === 'QUEUED' || olostepControl?.status === 'RUNNING';
  const olostepCooldown = olostepControl?.cooldownRemainingSeconds ?? 0;
  const canInitiateLiveFetch = Boolean(
    isAdmin &&
      olostepControl?.serverAllowed &&
      olostepControl?.providerConfigured &&
      !isOlostepActive &&
      olostepCooldown === 0 &&
      !startOlostepRun.isPending &&
      !cancelOlostepRun.isPending
  );

  const handleConfirmLiveFetch = async () => {
    if (!isAdmin || !canInitiateLiveFetch) return;
    setControlError(null);
    setControlNotice(null);
    const boundedQuery = buildDefaultResearchQuery().trim().slice(0, 200);
    const safeQuery = boundedQuery.length >= 2 ? boundedQuery : 'software engineering AI internship India 2026';
    const idempotencyKey =
      typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
        ? crypto.randomUUID()
        : `manual-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    try {
      const updated = await startOlostepRun.mutateAsync({
        query: safeQuery,
        country: 'India',
        state: selectedState || studentProfile?.state || undefined,
        city: selectedCity || undefined,
        category: selectedType !== 'all' ? selectedType : undefined,
        workMode:
          selectedWorkMode !== 'all'
            ? (selectedWorkMode as 'onsite' | 'hybrid' | 'remote')
            : undefined,
        limit: 10,
        enrichCompanies: true,
        idempotencyKey,
      });
      setConfirmLiveFetchOpen(false);
      trackEvent('opportunity_search_performed', {
        mode: 'olostep_admin_manual',
        environmentFilter: 'real',
        jobId: updated.activeRun?.jobId ?? undefined,
      });
      setControlNotice(
        `One-shot Live Web Intelligence run queued (${updated.activeRun?.jobId ?? 'background job'}). Activation resets automatically to OFF on completion.`
      );
    } catch (err) {
      setConfirmLiveFetchOpen(false);
      setControlError(
        err instanceof Error ? err.message : 'Unable to initiate Live Web Intelligence run.'
      );
    }
  };

  const handleCancelLiveFetch = async () => {
    if (!isAdmin) return;
    setControlError(null);
    setConfirmLiveFetchOpen(false);
    try {
      await cancelOlostepRun.mutateAsync();
      setControlNotice('Live Web Intelligence turned OFF and active run cancellation requested.');
    } catch (err) {
      setControlError(
        err instanceof Error ? err.message : 'Failed to disable or cancel Live Web Intelligence run.'
      );
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Opportunity Intelligence</h1>
              <Badge variant="cyan">Env A: Olostep + Crustdata</Badge>
              <Badge variant="amber">Env B: Sandbox</Badge>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Environment A indexes real external opportunities across India; Environment B hosts fictional Sandbox partners for safe Chromium automation.
            </p>
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-[#0B0F19] p-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setSemanticHits(null);
                setControlNotice(null);
                setControlError(null);
                setEnvironmentFilter('real');
              }}
              className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                environmentFilter === 'real' ? 'bg-cyan-600 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              Real-World (Env A)
            </button>
            <button
              type="button"
              onClick={() => {
                setSemanticHits(null);
                setControlNotice(null);
                setControlError(null);
                setEnvironmentFilter('simulation');
              }}
              className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                environmentFilter === 'simulation' ? 'bg-violet-600 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              Sandbox (Env B)
            </button>
            <button
              type="button"
              onClick={() => {
                setSemanticHits(null);
                setControlNotice(null);
                setControlError(null);
                setEnvironmentFilter('all');
              }}
              className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                environmentFilter === 'all' ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              All
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-6 gap-3 p-4 rounded-xl border border-slate-800 bg-[#0B0F19]">
          <div className="md:col-span-2">
            <Input
              id="opportunities-search"
              name="searchQuery"
              aria-label="Search opportunities"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                if (!e.target.value.trim()) {
                  setSemanticHits(null);
                  setDiscoveryMeta(null);
                  setSearchFallbackError(null);
                }
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && searchQuery.trim().length >= 2) {
                  e.preventDefault();
                  void handleHybridSearch();
                }
              }}
              placeholder="Skills, role, or org (e.g. FastAPI, ML, Intern)..."
            />
          </div>

          <select
            id="filter-city"
            name="city"
            aria-label="Filter by City"
            value={selectedCity}
            onChange={(e) => setSelectedCity(e.target.value)}
            className="flex h-10 w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-200"
          >
            <option value="">All India Cities</option>
            <option value="Hyderabad">Hyderabad (TS)</option>
            <option value="Bengaluru">Bengaluru (KA)</option>
            <option value="Pune">Pune (MH)</option>
            <option value="Chennai">Chennai (TN)</option>
            <option value="Mumbai">Mumbai (MH)</option>
            <option value="New Delhi">New Delhi / NCR</option>
          </select>

          <select
            id="filter-state"
            name="state"
            aria-label="Filter by State"
            value={selectedState}
            onChange={(e) => setSelectedState(e.target.value)}
            className="flex h-10 w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-200"
          >
            <option value="">All States</option>
            <option value="Telangana">Telangana</option>
            <option value="Karnataka">Karnataka</option>
            <option value="Maharashtra">Maharashtra</option>
            <option value="Tamil Nadu">Tamil Nadu</option>
            <option value="Delhi">Delhi NCR</option>
          </select>

          <select
            id="filter-work-mode"
            name="workMode"
            aria-label="Filter by Work Mode"
            value={selectedWorkMode}
            onChange={(e) => setSelectedWorkMode(e.target.value)}
            className="flex h-10 w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-200"
          >
            <option value="all">All Work Modes</option>
            <option value="onsite">Onsite</option>
            <option value="hybrid">Hybrid</option>
            <option value="remote">Remote</option>
          </select>

          <select
            id="filter-category"
            name="category"
            aria-label="Filter by Category"
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="flex h-10 w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-200"
          >
            <option value="all">All Categories</option>
            <option value="internship">Internship</option>
            <option value="full_time">Full Time</option>
            <option value="fellowship">Fellowship</option>
            <option value="hackathon">Hackathon</option>
            <option value="scholarship">Scholarship</option>
          </select>

          <div className="md:col-span-6 flex flex-wrap items-center justify-between gap-2 pt-1">
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="primary"
                size="sm"
                disabled={!user || searchQuery.trim().length < 2}
                isLoading={discoverMutation.isPending}
                onClick={() => void handleHybridSearch()}
              >
                <Search className="h-3.5 w-3.5 mr-1.5" />
                <span>Semantic Match (pgvector)</span>
              </Button>
            </div>

            <div className="flex items-center gap-4 text-xs text-slate-400 font-mono">
              <Link
                href="/sandbox/companies"
                className="text-violet-300 hover:underline inline-flex items-center gap-1 font-sans font-semibold"
              >
                <FlaskConical className="h-3.5 w-3.5" />
                <span>Env B Sandbox</span>
              </Link>
              <span>
                Showing <span className="text-cyan-400 font-bold">{filteredOpportunities.length}</span> matches
              </span>
            </div>
          </div>

          {(discoveryMeta || searchFallbackError) && (
            <div
              className={`md:col-span-6 rounded-lg border px-3 py-2 text-[11px] flex flex-wrap items-center justify-between gap-2 ${
                searchFallbackError || !discoveryMeta?.semanticAvailable
                  ? 'border-amber-500/40 bg-amber-950/25 text-amber-200'
                  : 'border-emerald-500/35 bg-emerald-950/20 text-emerald-200'
              }`}
            >
              {searchFallbackError ? (
                <span>{searchFallbackError}</span>
              ) : discoveryMeta ? (
                <>
                  <span className="font-medium">
                    Pipeline: <strong>{discoveryMeta.pipelineMode.replace(/_/g, ' ')}</strong>
                    {discoveryMeta.embeddingModelVersion
                      ? ` • Model: ${discoveryMeta.embeddingModelVersion}`
                      : ''}
                    {discoveryMeta.degradedReason ? ` • ${discoveryMeta.degradedReason}` : ''}
                  </span>
                  <span className="font-mono text-[10px]">
                    pgvector hits: {discoveryMeta.vectorHitsCount} • SQL hits: {discoveryMeta.sqlHitsCount} • Crustdata linked: {discoveryMeta.crustdataEnrichedCount ?? 0}
                  </span>
                </>
              ) : null}
            </div>
          )}
        </div>

        {isAdmin && environmentFilter !== 'simulation' && (
          <section
            aria-label="Live Web Intelligence Administrator Control"
            className="rounded-xl border border-slate-800 bg-[#0A0F1A] p-4 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Radio
                    className={`h-4 w-4 ${
                      isOlostepActive ? 'text-cyan-400 animate-pulse' : 'text-slate-400'
                    }`}
                  />
                  <span className="text-xs font-mono uppercase tracking-wider font-bold text-white">
                    [ LIVE WEB INTELLIGENCE ]
                  </span>
                  <Badge
                    variant={
                      olostepControl?.status === 'RUNNING'
                        ? 'cyan'
                        : olostepControl?.status === 'QUEUED'
                        ? 'amber'
                        : 'slate'
                    }
                  >
                    Status: {olostepControl?.status ?? 'OFF'}
                  </Badge>
                  <Badge variant="slate" className="text-[10px]">
                    <ShieldCheck className="h-3 w-3 mr-1 text-emerald-400" />
                    Admin One-Shot Control
                  </Badge>
                </div>
                <p className="text-[11px] text-slate-400">
                  Manual Olostep web discovery is disabled by default and scheduled polling remains{' '}
                  {olostepControl?.scheduledCronEnabled ? 'ENABLED' : 'OFF'}. Existing PostgreSQL opportunities remain active.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {isOlostepActive ? (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={cancelOlostepRun.isPending}
                    isLoading={cancelOlostepRun.isPending}
                    onClick={() => void handleCancelLiveFetch()}
                    className="border-rose-500/40 text-rose-300 hover:bg-rose-950/40"
                  >
                    <XCircle className="h-3.5 w-3.5 mr-1.5" />
                    <span>Cancel &amp; Disable</span>
                  </Button>
                ) : (
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={!canInitiateLiveFetch || confirmLiveFetchOpen}
                    isLoading={startOlostepRun.isPending}
                    onClick={() => {
                      setControlError(null);
                      setControlNotice(null);
                      setConfirmLiveFetchOpen(true);
                    }}
                  >
                    <Globe className="h-3.5 w-3.5 mr-1.5 text-cyan-400" />
                    <span>
                      {olostepCooldown > 0
                        ? `Cooldown (${olostepCooldown}s)`
                        : 'Enable & Fetch Once'}
                    </span>
                  </Button>
                )}
              </div>
            </div>

            {olostepControl && !olostepControl.serverAllowed && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-[11px] text-amber-200 flex items-center gap-2">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                <span>
                  Deployment permission <code>OLOSTEP_ALLOWED</code> is currently disabled on the server. Activation is blocked fail-closed.
                </span>
              </div>
            )}

            {olostepControl && olostepControl.serverAllowed && !olostepControl.providerConfigured && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-950/20 px-3 py-2 text-[11px] text-amber-200 flex items-center gap-2">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                <span>
                  Olostep API provider key is not configured on the backend server.
                </span>
              </div>
            )}

            {confirmLiveFetchOpen && !isOlostepActive && (
              <div className="rounded-lg border border-cyan-500/40 bg-cyan-950/20 p-3 flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs text-cyan-100 space-y-0.5 max-w-2xl">
                  <p className="font-semibold">Confirm bounded one-shot Olostep discovery run?</p>
                  <p className="text-[11px] text-cyan-200/80">
                    Query: &ldquo;{buildDefaultResearchQuery().trim().slice(0, 200)}&rdquo;. Activation will automatically reset to OFF after this job completes.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={startOlostepRun.isPending}
                    isLoading={startOlostepRun.isPending}
                    onClick={() => void handleConfirmLiveFetch()}
                  >
                    Confirm &amp; Fetch Once
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={startOlostepRun.isPending}
                    onClick={() => setConfirmLiveFetchOpen(false)}
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            )}

            {olostepControl?.activeRun && (
              <div
                role="status"
                aria-live="polite"
                className="rounded-lg border border-cyan-500/30 bg-cyan-950/15 px-3 py-2 text-[11px] text-cyan-100 flex flex-wrap items-center justify-between gap-2"
              >
                <span>
                  Active Job: <code className="text-cyan-300">{olostepControl.activeRun.jobId}</code> · Query: &ldquo;{olostepControl.activeRun.query}&rdquo;
                </span>
                <span className="font-mono uppercase text-cyan-300 font-semibold">
                  {olostepControl.activeRun.status}
                </span>
              </div>
            )}

            {olostepControl?.lastRun && (
              <div className="rounded-lg border border-slate-800 bg-[#070B14] px-3 py-2.5 flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-300">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-white">Last Manual Run:</span>
                  <Badge
                    variant={
                      olostepControl.lastRun.status === 'COMPLETED'
                        ? 'emerald'
                        : olostepControl.lastRun.status === 'CANCELLED'
                        ? 'amber'
                        : olostepControl.lastRun.status === 'FAILED'
                        ? 'danger'
                        : 'cyan'
                    }
                  >
                    {olostepControl.lastRun.status}
                  </Badge>
                  <span>Discovered: {olostepControl.lastRun.resultsDiscovered}</span>
                  <span>•</span>
                  <span className="text-emerald-400">Accepted: {olostepControl.lastRun.resultsAccepted}</span>
                  <span>•</span>
                  <span className="text-slate-400">Duplicate: {olostepControl.lastRun.resultsDuplicate}</span>
                  <span>•</span>
                  <span className="text-amber-300">Rejected: {olostepControl.lastRun.resultsRejected}</span>
                  <span>•</span>
                  <span>Provider calls: {olostepControl.lastRun.providerCallsCount}</span>
                  {olostepControl.lastRun.creditsConsumed !== null &&
                    olostepControl.lastRun.creditsConsumed !== undefined && (
                      <>
                        <span>•</span>
                        <span>Credits: {olostepControl.lastRun.creditsConsumed}</span>
                      </>
                    )}
                </div>
                {olostepMetrics && (
                  <span className="flex items-center gap-1.5 text-slate-400 font-mono">
                    <Activity className="h-3.5 w-3.5 text-cyan-400" />
                    <span>
                      Historical: {olostepMetrics.totalCalls} calls · {olostepMetrics.totalAccepted} verified
                    </span>
                  </span>
                )}
              </div>
            )}

            {olostepControl?.lastRun?.failureReason && (
              <div className="rounded-lg border border-rose-500/30 bg-rose-950/20 px-3 py-2 text-[11px] text-rose-200">
                Last run notice: {olostepControl.lastRun.failureReason}
              </div>
            )}

            {controlNotice && (
              <div className="rounded-lg border border-cyan-500/30 bg-cyan-950/20 px-3 py-2 text-[11px] text-cyan-200">
                {controlNotice}
              </div>
            )}

            {(controlError || olostepControlError) && (
              <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-[11px] text-rose-200">
                {controlError ??
                  (olostepControlError instanceof Error
                    ? olostepControlError.message
                    : 'Unable to load Live Web Intelligence control status.')}
              </div>
            )}
          </section>
        )}

        {error && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
            Could not load opportunities: {error instanceof Error ? error.message : 'Error'}
          </div>
        )}

        {isLoading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((k) => (
              <div key={k} className="h-28 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
            ))}
          </div>
        ) : filteredOpportunities.length === 0 ? (
          <div className="p-8 rounded-xl border border-slate-800 bg-[#0B0F19] text-center text-xs text-slate-400">
            No matching opportunities found. Adjust city, category, or mode filters to browse indexed opportunities.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {filteredOpportunities.map((opp) => {
              const isSaved = savedSet.has(opp.id);
              const isApplied = appliedSet.has(opp.id);
              const isSandbox = opp.opportunityEnvironment === 'simulation' || opp.isSimulated;
              return (
                <Card
                  key={opp.id}
                  className={`transition ${
                    isSandbox ? 'border-violet-500/30 hover:border-violet-400/60' : 'hover:border-slate-700'
                  }`}
                >
                  <CardContent className="p-5">
                    <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-4">
                      <div className="space-y-2 flex-1">
                        <div className="flex items-center gap-2 flex-wrap">
                          <Link href={`/opportunities/${opp.id}`} className="text-base font-bold text-white hover:text-cyan-300 transition">
                            {opp.title}
                          </Link>
                          <Badge variant={isSandbox ? 'amber' : 'cyan'} size="sm">
                            {isSandbox ? 'SANDBOX (ENV B)' : 'REAL EXTERNAL (ENV A)'}
                          </Badge>
                          {opp.verificationStatus && (
                            <Badge variant={opp.verificationStatus === 'accessible_verified' ? 'emerald' : 'slate'} size="sm">
                              {opp.verificationStatus.replace(/_/g, ' ')}
                            </Badge>
                          )}
                          {opp.matchScore != null && (
                            <Badge variant={opp.matchScore >= 85 ? 'cyan' : 'emerald'}>
                              <Sparkles className="h-3 w-3 mr-1" />
                              {Math.round(opp.matchScore)}% Match
                            </Badge>
                          )}
                          <Badge variant="slate" size="sm">
                            {opp.type.replace(/_/g, ' ')}
                          </Badge>
                        </div>

                        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
                          <span className="flex items-center gap-1 font-semibold text-slate-200">
                            <Building2 className="h-3.5 w-3.5 text-slate-400" />
                            {opp.organization}
                          </span>
                          <span className="flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5 text-slate-400" />
                            {opp.location}
                          </span>
                          {opp.sourceDomain && (
                            <span className="font-mono text-[10px] text-slate-500">
                              {opp.sourceDomain}
                            </span>
                          )}
                          {opp.stipendOrSalary && (
                            <span className="text-emerald-400 font-semibold">{opp.stipendOrSalary}</span>
                          )}
                          {opp.deadline && (
                            <span className="flex items-center gap-1 text-amber-400">
                              <Calendar className="h-3.5 w-3.5" />
                              Deadline: {new Date(opp.deadline).toLocaleDateString()}
                            </span>
                          )}
                        </div>

                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          {opp.requiredSkills.map((sk) => (
                            <span key={sk} className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-900 text-slate-300 border border-slate-800">
                              {sk}
                            </span>
                          ))}
                        </div>

                        {((opp.matchReasons && opp.matchReasons.length > 0) ||
                          (opp.missingSkills && opp.missingSkills.length > 0)) && (
                          <div className="pt-1 text-[11px] text-slate-400 space-y-0.5">
                            {opp.matchReasons && opp.matchReasons.length > 0 && (
                              <div className="text-cyan-200/90">
                                {opp.matchReasons.slice(0, 2).join(' • ')}
                              </div>
                            )}
                            {opp.missingSkills && opp.missingSkills.length > 0 && (
                              <div className="text-amber-300/90">
                                Missing skills: {opp.missingSkills.slice(0, 4).join(', ')}
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2 w-full lg:w-auto justify-end border-t lg:border-t-0 pt-3 lg:pt-0 border-slate-800">
                        <Button
                          variant="ghost"
                          size="sm"
                          disabled={!user}
                          onClick={() => void toggleSave.mutate({ opportunityId: opp.id, saved: !isSaved })}
                          className={isSaved ? 'text-amber-400' : 'text-slate-400'}
                          aria-label="Bookmark Opportunity"
                        >
                          <Bookmark className={`h-4 w-4 ${isSaved ? 'fill-amber-400' : ''}`} />
                        </Button>

                        <Link
                          href={`/opportunities/${opp.id}`}
                          className="inline-flex items-center justify-center font-medium rounded-lg transition border border-slate-700 hover:border-slate-500 text-slate-300 hover:text-white bg-transparent px-3 py-1.5 text-xs"
                        >
                          Inspect
                        </Link>

                        {isSandbox ? (
                          <Link
                            href={opp.sourceUrl}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white"
                          >
                            <span>Sandbox Form</span>
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        ) : (
                          <a
                            href={opp.sourceUrl}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-cyan-500/40 bg-cyan-950/30 text-xs font-semibold text-cyan-300 hover:bg-cyan-950/60"
                          >
                            <span>Official Link</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}

                        {isApplied ? (
                          <Button variant="secondary" size="sm" disabled>
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mr-1" />
                            Tracked
                          </Button>
                        ) : (
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={!user}
                            onClick={() => void createApp.mutate(opp.id)}
                          >
                            <span>Track</span>
                            <ArrowRight className="h-3.5 w-3.5 ml-1" />
                          </Button>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}

        {hasMoreCatalog && (
          <div className="flex justify-center pt-2">
            <Button
              variant="outline"
              size="md"
              isLoading={loadingMore}
              onClick={() => void handleLoadMore()}
            >
              <span>Load More Opportunities</span>
            </Button>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
