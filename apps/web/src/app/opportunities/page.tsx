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
  RefreshCw,
  FlaskConical,
  Activity,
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
  useOlostepMetrics,
  useOpportunities,
  useSavedOpportunities,
  useToggleSaveOpportunity,
  useVerifyOpportunitiesFreshness,
} from '@/lib/queries/useOpportunityOs';
import type { ApiOpportunity } from '@opportunity-os/shared-types';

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
  const [extraOpportunities, setExtraOpportunities] = useState<ApiOpportunity[]>([]);
  const [extraNextCursor, setExtraNextCursor] = useState<string | null>(null);
  const [extraHasMore, setExtraHasMore] = useState<boolean | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [researchBusy, setResearchBusy] = useState(false);
  const [researchStatus, setResearchStatus] = useState<string | null>(null);
  const autoSyncedRef = useRef(false);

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
  const { data: savedRows } = useSavedOpportunities();
  const { data: applications } = useApplications();
  const { data: olostepMetrics } = useOlostepMetrics();
  const verifyFreshness = useVerifyOpportunitiesFreshness();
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
      return;
    }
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
      trackEvent('opportunity_search_performed', {
        mode: 'semantic',
        environmentFilter,
        resultsCount: res.items.length,
        hasState: Boolean(selectedState),
        hasCity: Boolean(selectedCity),
      });
    } catch {
      setSemanticHits(null);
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

  const runLiveOlostepResearch = async (overrideQuery?: string) => {
    if (!user) return;
    setEnvironmentFilter('real');
    const q = (overrideQuery ?? buildDefaultResearchQuery()).trim();
    setResearchBusy(true);
    setResearchStatus(
      `Searching live Indian opportunities via Olostep & Crustdata${selectedCity ? ` (${selectedCity})` : ''}...`
    );
    try {
      const res = await apiClient.researchOpportunities({
        query: q,
        country: 'India',
        state: selectedState || studentProfile?.state || undefined,
        city: selectedCity || undefined,
        category: selectedType !== 'all' ? selectedType : undefined,
        workMode:
          selectedWorkMode !== 'all'
            ? (selectedWorkMode as 'onsite' | 'hybrid' | 'remote')
            : undefined,
        skills: studentProfile?.skills?.slice(0, 5),
        limit: 12,
        enrichCompanies: true,
      });
      setSemanticHits(res.opportunities);
      trackEvent('opportunity_search_performed', {
        mode: 'olostep',
        environmentFilter: 'real',
        resultsCount: res.opportunities.length,
        newlyAdded: res.discoveredCount,
      });
      void qc.invalidateQueries({ queryKey: ['opportunities'] });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepMetrics });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.analyticsOverview });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companies });
      setResearchStatus(
        `Olostep & Crustdata returned ${res.opportunities.length} verified real-world matches (${res.discoveredCount} newly added, ${res.deduplicatedCount} already indexed, ${res.filteredNoiseCount ?? 0} listicles filtered).`
      );
    } catch (err) {
      setResearchStatus(err instanceof Error ? err.message : 'External research unavailable.');
    } finally {
      setResearchBusy(false);
    }
  };

  useEffect(() => {
    if (!user || isLoading || autoSyncedRef.current || semanticHits !== null) return;
    const realItems = (oppPage?.items ?? []).filter(
      (i) => i.opportunityEnvironment !== 'simulation' && !i.isSimulated
    );
    if (realItems.length <= 2 && environmentFilter === 'real') {
      autoSyncedRef.current = true;
      void runLiveOlostepResearch('software engineering AI internship India 2026 apply');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, isLoading, oppPage?.items?.length, environmentFilter]);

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
                setResearchStatus(null);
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
                setResearchStatus(null);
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
                setResearchStatus(null);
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
                if (!e.target.value.trim()) setSemanticHits(null);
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

              <Button
                variant="outline"
                size="sm"
                disabled={!user}
                isLoading={researchBusy}
                onClick={() => void runLiveOlostepResearch()}
              >
                <Globe className="h-3.5 w-3.5 mr-1.5 text-cyan-400" />
                <span>Discover Fresh Real Roles (Olostep)</span>
              </Button>

              <Button
                variant="ghost"
                size="sm"
                disabled={!user}
                isLoading={verifyFreshness.isPending}
                onClick={() =>
                  void verifyFreshness.mutateAsync(15).then((r) => {
                    setResearchStatus(
                      `URL Liveness Audit: ${r.checked} checked (${r.accessible_verified} active, ${r.expired_or_removed} expired/removed).`
                    );
                  })
                }
              >
                <RefreshCw className="h-3.5 w-3.5 mr-1.5 text-emerald-400" />
                <span>Verify Link Freshness</span>
              </Button>
            </div>

            <div className="text-xs text-slate-400 font-mono">
              Showing <span className="text-cyan-400 font-bold">{filteredOpportunities.length}</span> matches
            </div>
          </div>
        </div>

        {olostepMetrics && environmentFilter !== 'simulation' && (
          <div className="rounded-xl border border-slate-800 bg-[#0A0F1A] px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-300">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-cyan-400" />
              <span className="font-semibold text-white">Olostep Intelligence Telemetry:</span>
              <span>{olostepMetrics.totalCalls} calls</span>
              <span>•</span>
              <span className="text-emerald-400">{olostepMetrics.totalAccepted} verified listings</span>
              <span>•</span>
              <span className="text-amber-300">{olostepMetrics.totalFilteredNoise} listicles filtered</span>
              <span>•</span>
              <span>{olostepMetrics.avgLatencyMs}ms avg latency</span>
            </div>
            <Link href="/sandbox/companies" className="text-violet-300 hover:underline flex items-center gap-1 font-semibold">
              <FlaskConical className="h-3.5 w-3.5" />
              <span>Visit Env B Sandbox Companies</span>
            </Link>
          </div>
        )}

        {researchStatus && (
          <div className="p-3 rounded-xl border border-cyan-500/30 bg-cyan-950/20 text-xs text-cyan-200">
            {researchStatus}
          </div>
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
            No matching opportunities found. Adjust city/mode filters or run Olostep Discovery above.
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
