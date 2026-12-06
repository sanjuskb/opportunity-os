'use client';

import React, { useState } from 'react';
import { Bell, CheckCircle2, Eye, Trash2, Plus, Pause, Play } from 'lucide-react';
import { DashboardLayout } from '../../components/dashboard/DashboardLayout';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Card, CardContent } from '../../components/ui/Card';
import { useAuth } from '@/components/auth/AuthProvider';
import {
  useCreateWatchtowerMonitor,
  useDeleteWatchtowerMonitor,
  useMarkNotificationRead,
  useNotifications,
  useUpdateWatchtowerMonitor,
  useWatchtowerMonitors,
} from '@/lib/queries/useOpportunityOs';

export default function NotificationsPage() {
  const { user } = useAuth();
  const { data: liveNotifications, isLoading, error } = useNotifications();
  const { data: monitors } = useWatchtowerMonitors();
  const markRead = useMarkNotificationRead();
  const createMonitor = useCreateWatchtowerMonitor();
  const updateMonitor = useUpdateWatchtowerMonitor();
  const deleteMonitor = useDeleteWatchtowerMonitor();

  const [targetOrg, setTargetOrg] = useState('');
  const [targetUrl, setTargetUrl] = useState('');
  const [frequency, setFrequency] = useState<'daily' | 'weekly' | 'hourly'>('daily');
  const [monMsg, setMonMsg] = useState<string | null>(null);

  const items = liveNotifications ?? [];
  const monitorList = monitors ?? [];

  const handleMarkAllRead = async () => {
    for (const item of items) {
      if (!item.isRead) {
        await markRead.mutateAsync(item.id);
      }
    }
  };

  const handleAddMonitor = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetOrg.trim()) return;
    setMonMsg(null);
    try {
      await createMonitor.mutateAsync({
        targetOrganization: targetOrg.trim(),
        targetUrl: targetUrl.trim() || undefined,
        frequency,
      });
      setTargetOrg('');
      setTargetUrl('');
      setMonMsg(
        'Watchtower monitor saved to PostgreSQL (automatic Olostep background polling remains OFF until activated by an administrator).'
      );
    } catch (err) {
      setMonMsg(err instanceof Error ? err.message : 'Unable to create monitor.');
    }
  };

  return (
    <DashboardLayout>
      <div className="space-y-8 max-w-4xl">
        <div className="space-y-4">
          <div className="flex items-center justify-between pb-4 border-b border-slate-800">
            <div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Notifications &amp; Watchtower</h1>
              <p className="text-xs sm:text-sm text-slate-400 mt-1">
                Real-time application updates, deadline alerts, and Olostep career-page monitors.
              </p>
            </div>

            {items.some((i) => !i.isRead) && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleMarkAllRead()}
                isLoading={markRead.isPending}
              >
                <span>Mark All as Read</span>
              </Button>
            )}
          </div>

          {!user && (
            <div className="p-4 rounded-xl border border-slate-800 bg-[#0B0F19] text-xs text-slate-400">
              Sign in to view your persisted notification stream and Watchtower monitors.
            </div>
          )}

          {error && (
            <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
              Failed to load notifications: {error instanceof Error ? error.message : 'Unknown error'}
            </div>
          )}

          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((k) => (
                <div key={k} className="h-20 rounded-xl border border-slate-800 bg-[#0B0F19] animate-pulse" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="p-8 rounded-xl border border-slate-800 bg-[#0B0F19] text-center space-y-2">
              <CheckCircle2 className="h-6 w-6 text-emerald-400 mx-auto" />
              <div className="text-sm font-semibold text-white">You&apos;re all caught up</div>
              <p className="text-xs text-slate-400">No notifications recorded yet.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((notif) => (
                <div
                  key={notif.id}
                  onClick={() => {
                    if (!notif.isRead) void markRead.mutate(notif.id);
                  }}
                  className={`p-4 rounded-xl border text-xs cursor-pointer transition flex items-start gap-3.5 ${
                    notif.isRead
                      ? 'border-slate-800 bg-[#0B0F19] text-slate-400'
                      : 'border-cyan-500/40 bg-cyan-950/20 text-slate-200'
                  }`}
                >
                  <div className="p-2 rounded-lg bg-slate-800 text-cyan-400 shrink-0 mt-0.5">
                    <Bell className="h-4 w-4" />
                  </div>
                  <div className="flex-1 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white text-sm">{notif.title}</span>
                      <span className="text-[11px] text-slate-400">
                        {notif.createdAt ? new Date(notif.createdAt).toLocaleString() : 'Recent'}
                      </span>
                    </div>
                    <p className="text-xs text-slate-300 leading-relaxed">{notif.message}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {user && (
          <Card>
            <CardContent className="p-5 space-y-4">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <Eye className="h-4 w-4 text-cyan-400" />
                <span>Opportunity Watchtower Monitors ({monitorList.length})</span>
              </div>
              {monMsg && <p className="text-xs text-cyan-300">{monMsg}</p>}
              <form onSubmit={handleAddMonitor} className="grid grid-cols-1 md:grid-cols-4 gap-2.5">
                <Input
                  value={targetOrg}
                  onChange={(e) => setTargetOrg(e.target.value)}
                  placeholder="Organization (e.g. Razorpay)"
                  required
                />
                <Input
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                  placeholder="Careers URL (optional https://...)"
                />
                <select
                  id="watchtower-frequency"
                  name="frequency"
                  aria-label="Monitor frequency"
                  value={frequency}
                  onChange={(e) => setFrequency(e.target.value as 'daily' | 'weekly' | 'hourly')}
                  className="h-10 rounded-lg border border-slate-800 bg-slate-900 px-3 text-xs text-slate-200"
                >
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="hourly">Hourly</option>
                </select>
                <Button type="submit" variant="primary" size="md" isLoading={createMonitor.isPending}>
                  <Plus className="h-3.5 w-3.5 mr-1" />
                  <span>Add Monitor</span>
                </Button>
              </form>

              <div className="space-y-2">
                {monitorList.map((m) => (
                  <div
                    key={m.id}
                    className="p-3 rounded-lg border border-slate-800 bg-[#0B0F19] flex flex-wrap items-center justify-between gap-3 text-xs"
                  >
                    <div>
                      <div className="font-bold text-white flex items-center gap-2">
                        <span>{m.targetOrganization}</span>
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            m.isActive ? 'bg-emerald-950/60 text-emerald-300' : 'bg-slate-800 text-slate-400'
                          }`}
                        >
                          {m.isActive ? 'Active' : 'Paused'}
                        </span>
                      </div>
                      <div className="text-slate-400">
                        Frequency: {String(m.criteria?.frequency || 'daily')}
                        {m.criteria?.targetUrl ? ` • ${String(m.criteria.targetUrl)}` : ''}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <select
                        id={`monitor-freq-${m.id}`}
                        name={`monitorFreq-${m.id}`}
                        aria-label={`Change frequency for ${m.targetOrganization}`}
                        value={String(m.criteria?.frequency || 'daily')}
                        onChange={(e) =>
                          void updateMonitor.mutateAsync({
                            monitorId: m.id,
                            payload: { frequency: e.target.value as 'hourly' | 'daily' | 'weekly' },
                          })
                        }
                        className="h-8 rounded border border-slate-800 bg-slate-900 px-2 text-[11px] text-slate-200"
                      >
                        <option value="hourly">Hourly</option>
                        <option value="daily">Daily</option>
                        <option value="weekly">Weekly</option>
                      </select>
                      <button
                        type="button"
                        onClick={() =>
                          void updateMonitor.mutateAsync({
                            monitorId: m.id,
                            payload: { isActive: !m.isActive },
                          })
                        }
                        className="p-1.5 rounded text-slate-400 hover:text-cyan-300 hover:bg-cyan-950/30"
                        aria-label={m.isActive ? `Pause monitor ${m.targetOrganization}` : `Resume monitor ${m.targetOrganization}`}
                      >
                        {m.isActive ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                      </button>
                      <button
                        type="button"
                        onClick={() => void deleteMonitor.mutate(m.id)}
                        className="p-1.5 rounded text-slate-400 hover:text-rose-300 hover:bg-rose-950/30"
                        aria-label="Delete monitor"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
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
