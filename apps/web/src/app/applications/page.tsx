'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Bot, CheckCircle2, ShieldCheck, AlertTriangle } from 'lucide-react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Card, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Tabs } from '../../components/ui/Tabs';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useApplications,
  useBrowserLogs,
  useDecideApproval,
  useExecuteApprovedApplication,
  useOpportunities,
  usePendingApprovals,
  usePrepareAutomation,
  useVerifyManualApplicationReceipt,
} from '@/lib/queries/useOpportunityOs';
import { BrowserScreenshotPreview } from '../../components/agent-control/BrowserScreenshotPreview';

function maskPacketFieldValue(key: string, val: unknown): string {
  const raw = String(val ?? '').trim();
  if (!raw) return '';
  const lowKey = key.toLowerCase();
  if (lowKey.includes('email') && raw.includes('@')) {
    const [local, domain] = raw.split('@', 2);
    const prefix = local.slice(0, 2);
    return `${prefix}***@${domain}`;
  }
  if (lowKey.includes('phone') || lowKey.includes('mobile')) {
    const digits = raw.replace(/\D/g, '');
    return `••••••${digits.slice(-4) || '0000'}`;
  }
  return raw;
}

export default function ApplicationsPage() {
  const { user } = useAuth();
  const { data: applications, isLoading } = useApplications();
  const { data: oppPage } = useOpportunities({ limit: 50 });
  const { data: simOppPage } = useOpportunities({ environment: 'simulation', limit: 50 });
  const { data: pendingApprovals } = usePendingApprovals();
  const { data: browserLogs } = useBrowserLogs();
  const prepareMutation = usePrepareAutomation();
  const decideMutation = useDecideApproval();
  const executeMutation = useExecuteApprovedApplication();
  const verifyManualMutation = useVerifyManualApplicationReceipt();

  const [activeTab, setActiveTab] = useState('all');
  const [manualReceiptAppId, setManualReceiptAppId] = useState<string | null>(null);
  const [manualReceiptCode, setManualReceiptCode] = useState('');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const apps = applications ?? [];
  const opps = React.useMemo(() => {
    const merged = new Map<string, NonNullable<typeof oppPage>['items'][number]>();
    for (const item of oppPage?.items ?? []) {
      merged.set(item.id, item);
    }
    for (const item of simOppPage?.items ?? []) {
      merged.set(item.id, item);
    }
    return Array.from(merged.values());
  }, [oppPage?.items, simOppPage?.items]);
  const approvals = pendingApprovals ?? [];
  const logs = browserLogs ?? [];

  const tabs = [
    { id: 'all', label: 'All Applications', count: apps.length },
    { id: 'submitted', label: 'Submitted', count: apps.filter((a) => a.status === 'submitted').length },
    {
      id: 'ready_for_review',
      label: 'Awaiting Approval',
      count: apps.filter((a) => a.status === 'ready_for_review' || a.status === 'approved').length,
    },
    { id: 'drafting', label: 'Drafting', count: apps.filter((a) => a.status === 'drafting').length },
  ];

  const filteredApplications = apps.filter((app) => {
    if (activeTab === 'all') return true;
    if (activeTab === 'ready_for_review') {
      return app.status === 'ready_for_review' || app.status === 'approved';
    }
    return app.status === activeTab;
  });

  const handlePrepare = async (applicationId: string) => {
    setErrorMsg(null);
    setStatusMessage(null);
    try {
      const res = await prepareMutation.mutateAsync({ applicationId });
      setStatusMessage(res.message);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Automation prepare failed.');
    }
  };

  const handleDecision = async (approvalId: string, approved: boolean, executeSubmission = false) => {
    setErrorMsg(null);
    setStatusMessage(null);
    try {
      const res = await decideMutation.mutateAsync({ approvalId, approved, executeSubmission });
      setStatusMessage(
        `Approval decision recorded: ${res.status}${res.workflowResumed ? ` • LangGraph resumed (${res.resumedStage})` : ''}`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Approval decision failed.');
    }
  };

  const handleExecuteApproved = async (applicationId: string, approvalRequestId: string) => {
    setErrorMsg(null);
    setStatusMessage(null);
    try {
      const res = await executeMutation.mutateAsync({ applicationId, approvalRequestId });
      setStatusMessage(res.message);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Approved execution failed.');
    }
  };

  const handleSubmitManualReceipt = async (applicationId: string, sourceUrl?: string | null) => {
    setErrorMsg(null);
    setStatusMessage(null);
    try {
      const updated = await verifyManualMutation.mutateAsync({
        applicationId,
        payload: {
          confirmationCode: manualReceiptCode.trim(),
          portalUrl: sourceUrl ?? null,
        },
      });
      setManualReceiptAppId(null);
      setManualReceiptCode('');
      setStatusMessage(
        `Verified manual external receipt ${updated.confirmationCode} cleanly in ledger.`
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Manual receipt verification failed.');
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Application Command Center</h1>
              <Badge variant="cyan">Human-in-the-Loop Gate</Badge>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Playwright pre-fills supported forms and halts before submission until you explicitly approve.
            </p>
          </div>

          <Link href="/opportunities">
            <Button variant="glow" size="sm">
              <span>Discover More Roles</span>
              <ArrowRight className="h-4 w-4 ml-1" />
            </Button>
          </Link>
        </div>

        {statusMessage && (
          <div className="p-4 rounded-xl border border-emerald-500/40 bg-emerald-950/30 text-emerald-200 text-xs flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{statusMessage}</span>
          </div>
        )}

        {errorMsg && (
          <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-rose-200 text-xs flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {approvals.length > 0 && (
          <Card className="border-amber-500/40 bg-amber-950/15">
            <CardContent className="p-5 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-amber-300 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4" />
                <span>Pending Human Approvals ({approvals.length})</span>
              </div>
              {approvals.map((apr) => {
                const opp = opps.find((o) => o.id === apr.opportunityId);
                const appMatch = apps.find((a) => a.opportunityId === apr.opportunityId);
                const shotLog = logs.find(
                  (l) => l.sessionId === apr.sessionId && Boolean(l.screenshotUrl)
                );
                const summaryObj = (apr.payloadSummary ?? {}) as Record<string, unknown>;
                const filledFields =
                  summaryObj.filled_fields && typeof summaryObj.filled_fields === 'object'
                    ? Object.entries(summaryObj.filled_fields as Record<string, unknown>)
                    : [];
                const portalUrl = typeof summaryObj.portal_url === 'string' ? summaryObj.portal_url : null;
                return (
                  <div key={apr.id} className="p-3 rounded-lg border border-amber-500/30 bg-[#0B0F19] space-y-3 text-xs">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <div className="font-bold text-white">
                          {opp?.title || appMatch?.opportunityTitle || apr.opportunityId}
                        </div>
                        <div className="text-slate-400">
                          Action: {apr.actionType} • Status: {apr.status}
                          {portalUrl ? ` • Portal: ${portalUrl}` : ''}
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Button variant="outline" size="sm" onClick={() => void handleDecision(apr.id, false, false)}>
                          Reject
                        </Button>
                        <Button variant="outline" size="sm" onClick={() => void handleDecision(apr.id, true, false)}>
                          Approve
                        </Button>
                        <Button variant="glow" size="sm" onClick={() => void handleDecision(apr.id, true, true)}>
                          Approve &amp; Resume Agent
                        </Button>
                      </div>
                    </div>
                    {filledFields.length > 0 && (
                      <div className="rounded border border-slate-800 bg-slate-900/60 p-2.5 text-[11px] text-slate-300 space-y-1">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                          Prepared Form Packet Preview
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1">
                          {filledFields.slice(0, 8).map(([k, v]) => (
                            <div key={k} className="truncate">
                              <span className="text-slate-500">{k}:</span>{' '}
                              <span className="text-slate-200">{maskPacketFieldValue(k, v)}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                    {shotLog && <BrowserScreenshotPreview logId={shotLog.id} />}
                  </div>
                );
              })}
            </CardContent>
          </Card>
        )}

        <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

        {isLoading ? (
          <div className="h-40 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
        ) : filteredApplications.length === 0 ? (
          <div className="p-8 rounded-xl border border-slate-800 bg-[#0B0F19] text-center text-xs text-slate-400">
            No applications in this category yet.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {filteredApplications.map((app) => {
              const opp = opps.find((o) => o.id === app.opportunityId);
              const matchedApproval = approvals.find((apr) => apr.opportunityId === app.opportunityId);
              const resolvedApprovalId = matchedApproval?.id ?? app.latestApprovalId ?? null;
              const oppTitle = opp?.title || app.opportunityTitle || app.opportunityId;
              const oppOrg = opp?.organization || app.organizationName || 'Organization';
              const oppSourceUrl = opp?.sourceUrl || app.sourceUrl || null;
              const isSimulation = Boolean(
                opp
                  ? opp.opportunityEnvironment === 'simulation' || opp.isSimulated
                  : app.opportunityEnvironment === 'simulation' || app.isSimulated
              );
              return (
                <Card key={app.id} className="hover:border-slate-700 transition">
                  <CardContent className="p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                    <div className="space-y-1.5 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-bold text-white text-base">{oppTitle}</span>
                        <Badge
                          variant={
                            app.status === 'submitted' || app.status === 'receipt_verified'
                              ? 'emerald'
                              : app.status === 'failed' || app.status === 'rejected'
                              ? 'danger'
                              : app.status === 'ready_for_review' ||
                                app.status === 'requires_manual_completion'
                              ? 'amber'
                              : 'slate'
                          }
                        >
                          {app.status.replace(/_/g, ' ')}
                        </Badge>
                        {app.receipt ? (
                          <Badge variant="emerald">
                            Verified Receipt: {app.receipt.receiptCode}
                          </Badge>
                        ) : app.confirmationCode ? (
                          <Badge variant="slate">Unverified Ref: {app.confirmationCode}</Badge>
                        ) : null}
                      </div>
                      <div className="text-xs text-slate-400 flex items-center gap-3 flex-wrap">
                        <span className="font-medium text-slate-200">{oppOrg}</span>
                        <span>•</span>
                        <span>Method: {app.submissionMethod}</span>
                        <span>•</span>
                        <span>Created {app.createdAt ? new Date(app.createdAt).toLocaleDateString() : 'Recent'}</span>
                        {app.receipt?.integrityHash && (
                          <>
                            <span>•</span>
                            <span className="font-mono text-[10px] text-emerald-300">
                              Hash: {app.receipt.integrityHash.slice(0, 12)}…
                            </span>
                          </>
                        )}
                      </div>
                      {app.lastError && (
                        <div className="text-[11px] text-rose-300 mt-1">
                          Submission Error: {app.lastError}
                        </div>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {!isSimulation ? (
                        <div className="flex flex-wrap items-center gap-2">
                          {oppSourceUrl ? (
                            <a
                              href={oppSourceUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center px-3 py-1.5 rounded-lg border border-cyan-500/40 bg-cyan-950/30 text-xs font-semibold text-cyan-300 hover:bg-cyan-950/60"
                            >
                              <span>Apply Externally (Manual)</span>
                              <ArrowRight className="h-3.5 w-3.5 ml-1" />
                            </a>
                          ) : (
                            <Link
                              href={`/opportunities/${app.opportunityId}`}
                              className="inline-flex items-center px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900/60 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                            >
                              <span>View Opportunity Details</span>
                              <ArrowRight className="h-3.5 w-3.5 ml-1" />
                            </Link>
                          )}
                          {!app.receipt && (
                            manualReceiptAppId === app.id ? (
                              <form
                                onSubmit={(e) => {
                                  e.preventDefault();
                                  void handleSubmitManualReceipt(app.id, oppSourceUrl);
                                }}
                                className="flex items-center gap-1.5"
                              >
                                <input
                                  type="text"
                                  value={manualReceiptCode}
                                  onChange={(e) => setManualReceiptCode(e.target.value)}
                                  placeholder="Portal receipt ID (min 6 chars)"
                                  aria-label="External confirmation receipt ID"
                                  className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-white focus:border-emerald-400 focus:outline-none"
                                  required
                                />
                                <Button
                                  type="submit"
                                  variant="primary"
                                  size="sm"
                                  isLoading={verifyManualMutation.isPending}
                                >
                                  Verify
                                </Button>
                              </form>
                            ) : (
                              <Button
                                variant="outline"
                                size="sm"
                                disabled={!user}
                                onClick={() => {
                                  setManualReceiptAppId(app.id);
                                  setManualReceiptCode('');
                                }}
                              >
                                Record Receipt
                              </Button>
                            )
                          )}
                        </div>
                      ) : (
                        (app.status === 'drafting' || app.status === 'eligible' || app.status === 'failed') && (
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={!user}
                            isLoading={prepareMutation.isPending}
                            onClick={() => void handlePrepare(app.id)}
                          >
                            <Bot className="h-3.5 w-3.5 mr-1" />
                            <span>Prepare Sandbox Form</span>
                          </Button>
                        )
                      )}
                      {app.status === 'approved' && resolvedApprovalId && isSimulation && (
                        <Button
                          variant="glow"
                          size="sm"
                          isLoading={executeMutation.isPending}
                          onClick={() => void handleExecuteApproved(app.id, resolvedApprovalId)}
                        >
                          Execute Approved Submit
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}

        {logs.length > 0 && (
          <Card className="border-slate-800 bg-[#0B0F19]">
            <CardContent className="p-5 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-cyan-300">
                Browser Execution Logs ({logs.length})
              </div>
              <div className="space-y-2.5">
                {logs.slice(0, 6).map((log) => (
                  <div
                    key={log.id}
                    className="p-3 rounded-lg border border-slate-800 bg-slate-950/60 space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <span className="font-semibold text-white">{log.stepDescription}</span>
                      <Badge variant={log.isSuccess ? 'emerald' : 'slate'}>
                        {log.actionType}
                      </Badge>
                    </div>
                    {log.screenshotUrl && (
                      <BrowserScreenshotPreview
                        logId={log.id}
                        label={
                          log.actionType === 'submit'
                            ? 'Playwright Post-Submit Screenshot'
                            : 'Playwright Pre-Submit Screenshot'
                        }
                      />
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </DashboardLayout>
  );
}
