'use client';

import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query';
import type { DiscoverOpportunitiesParams, ListOpportunitiesParams } from '@opportunity-os/api-client';
import type {
  CanonicalCareerPassportPatchPayload,
  CompanyRegisterPayload,
  CompanyVerificationDocType,
  CompanyVerificationUpsertPayload,
  EducationCreatePayload,
  IndianLanguage,
  InterviewRespondPayload,
  ManualReceiptVerifyPayload,
  OlostepControlStatusRecord,
  OlostepManualRunPayload,
  StudentProfileUpsertPayload,
  UserPreferencesUpdatePayload,
  VoicePassportTurnRequest,
  VoiceSynthesizeRequest,
} from '@opportunity-os/shared-types';
import { useAuth } from '@/components/auth/AuthProvider';
import { trackEvent } from '@/lib/observability/posthog';

export const QUERY_KEYS = {
  userProfile: ['userProfile'] as const,
  roleRequests: ['roleRequests'] as const,
  studentProfile: ['studentProfile'] as const,
  education: ['education'] as const,
  careerPassport: ['careerPassport'] as const,
  canonicalPassport: ['canonicalPassport'] as const,
  userPreferences: ['userPreferences'] as const,
  opportunities: (params?: Record<string, unknown>) => ['opportunities', params ?? {}] as const,
  opportunityDetail: (id: string) => ['opportunityDetail', id] as const,
  sandboxCompanies: ['sandboxCompanies'] as const,
  sandboxCompany: (slug: string) => ['sandboxCompany', slug] as const,
  olostepMetrics: ['olostepMetrics'] as const,
  olostepControlStatus: ['olostepControlStatus'] as const,
  savedOpportunities: ['savedOpportunities'] as const,
  applications: ['applications'] as const,
  approvals: ['approvals'] as const,
  notifications: ['notifications'] as const,
  resumes: ['resumes'] as const,
  companies: ['companies'] as const,
  monitors: ['monitors'] as const,
  voiceSessions: ['voiceSessions'] as const,
  conversations: ['conversations'] as const,
  interviewSessions: ['interviewSessions'] as const,
  analyticsOverview: ['analyticsOverview'] as const,
  agentSessions: ['agentSessions'] as const,
  browserLogs: ['browserLogs'] as const,
  companyCandidates: (q?: string) => ['companyCandidates', q ?? ''] as const,
  companyApplicants: ['companyApplicants'] as const,
  companyOpportunities: ['companyOpportunities'] as const,
  companyVerification: ['companyVerification'] as const,
  adminCompanyVerifications: (status?: string) => ['adminCompanyVerifications', status ?? ''] as const,
  adminInstitutions: ['adminInstitutions'] as const,
  universityOverview: ['universityOverview'] as const,
  universityStudents: (params?: Record<string, unknown> | string) =>
    ['universityStudents', params ?? ''] as const,
  universityApplications: (params?: Record<string, unknown>) =>
    ['universityApplications', params ?? {}] as const,
  universityAuditLogs: ['universityAuditLogs'] as const,
  universityConsent: ['universityConsent'] as const,
};

function invalidatePassportGraph(qc: QueryClient): void {
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.userProfile });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.studentProfile });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.education });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.careerPassport });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.canonicalPassport });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.resumes });
  void qc.invalidateQueries({ queryKey: QUERY_KEYS.analyticsOverview });
  void qc.invalidateQueries({ queryKey: ['opportunities'] });
}

export function useUserProfile() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.userProfile,
    queryFn: () => apiClient.getMyProfile(),
    enabled: Boolean(user) && !loading,
  });
}

export function useUpdateUserProfile() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      fullName?: string;
      avatarUrl?: string;
      preferredLanguage?: string;
      userRole?: 'student' | 'company' | 'university';
    }) => apiClient.updateMyProfile(payload),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useStudentProfile(options?: { enabled?: boolean }) {
  const { user, apiClient, loading } = useAuth();
  const extraEnabled = options?.enabled ?? true;
  return useQuery({
    queryKey: QUERY_KEYS.studentProfile,
    queryFn: () => apiClient.getStudentProfile(),
    enabled: extraEnabled && Boolean(user) && !loading,
    retry: false,
  });
}

export function useUpsertStudentProfile() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: StudentProfileUpsertPayload) => apiClient.upsertStudentProfile(payload),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useCanonicalCareerPassport() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.canonicalPassport,
    queryFn: () => apiClient.getCanonicalCareerPassport(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function usePatchCanonicalCareerPassport() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CanonicalCareerPassportPatchPayload) =>
      apiClient.patchCanonicalCareerPassport(payload),
    onSuccess: (data) => {
      qc.setQueryData(QUERY_KEYS.canonicalPassport, data);
      invalidatePassportGraph(qc);
    },
  });
}

export function useCareerPassport() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.careerPassport,
    queryFn: () => apiClient.getCareerPassport(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useAddCareerPassportItem() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      category:
        | 'verified_achievements'
        | 'coursework'
        | 'certifications'
        | 'projects'
        | 'work_experience';
      item: Record<string, unknown>;
    }) => apiClient.addCareerPassportItem(payload.category, payload.item),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useDeleteCareerPassportItem() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (itemId: string) => apiClient.deleteCareerPassportItem(itemId),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useOpportunities(params: ListOpportunitiesParams = {}) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.opportunities(params as Record<string, unknown>),
    queryFn: () => apiClient.listOpportunities(params),
    enabled: Boolean(user) && !loading,
  });
}

export function useDiscoverOpportunities() {
  const { apiClient } = useAuth();
  return useMutation({
    mutationFn: (params: DiscoverOpportunitiesParams) =>
      apiClient.discoverOpportunities(params),
  });
}

export function useOpportunityDetail(id: string) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.opportunityDetail(id),
    queryFn: () => apiClient.getOpportunity(id),
    enabled: Boolean(user) && !loading && Boolean(id),
  });
}

export function useSavedOpportunities() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.savedOpportunities,
    queryFn: () => apiClient.listSavedOpportunities(),
    enabled: Boolean(user) && !loading,
  });
}

export function useToggleSaveOpportunity() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ opportunityId, saved }: { opportunityId: string; saved: boolean }) =>
      apiClient.toggleSaveOpportunity(opportunityId, saved),
    onSuccess: (_data, variables) => {
      trackEvent('opportunity_saved', {
        opportunityId: variables.opportunityId,
        saved: variables.saved,
      });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.savedOpportunities });
    },
  });
}

export function useEvaluateEligibility() {
  const { apiClient } = useAuth();
  return useMutation({
    mutationFn: (opportunityId: string) => apiClient.checkEligibility(opportunityId),
  });
}

export function useApplications() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.applications,
    queryFn: () => apiClient.listApplications(),
    enabled: Boolean(user) && !loading,
  });
}

export function useCreateApplication() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (opportunityId: string) => apiClient.createApplication(opportunityId),
    onSuccess: (created) => {
      trackEvent('application_created', {
        opportunityId: created.opportunityId,
      });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
    },
  });
}

export function useVerifyManualApplicationReceipt() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      applicationId,
      payload,
    }: {
      applicationId: string;
      payload: ManualReceiptVerifyPayload;
    }) => apiClient.verifyManualApplicationReceipt(applicationId, payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
    },
  });
}

export function usePrepareAutomation() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ applicationId, portalUrl }: { applicationId: string; portalUrl?: string | null }) =>
      apiClient.prepareApplicationAutomation(applicationId, portalUrl),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.approvals });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.browserLogs });
    },
  });
}

export function useExecuteApprovedApplication() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      applicationId,
      approvalRequestId,
    }: {
      applicationId: string;
      approvalRequestId: string;
    }) => apiClient.executeApprovedApplication(applicationId, approvalRequestId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.approvals });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.browserLogs });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
    },
  });
}

export function usePendingApprovals() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.approvals,
    queryFn: () => apiClient.listPendingApprovals(),
    enabled: Boolean(user) && !loading,
  });
}

export function useDecideApproval() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      approvalId,
      approved,
      rejectionReason,
      executeSubmission = false,
    }: {
      approvalId: string;
      approved: boolean;
      rejectionReason?: string;
      executeSubmission?: boolean;
    }) => apiClient.approveAction(approvalId, approved, rejectionReason, executeSubmission),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.approvals });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.agentSessions });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.browserLogs });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.interviewSessions });
    },
  });
}

export function useNotifications() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.notifications,
    queryFn: () => apiClient.listNotifications(),
    enabled: Boolean(user) && !loading,
  });
}

export function useMarkNotificationRead() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.markNotificationRead(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
    },
  });
}

export function useResumes() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.resumes,
    queryFn: () => apiClient.listResumes(),
    enabled: Boolean(user) && !loading,
  });
}

export function useUploadResume() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      file,
      title,
      syncToProfile = true,
    }: {
      file: File;
      title?: string;
      syncToProfile?: boolean;
    }) => apiClient.uploadResumeFile(file, { title, syncToProfile }),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useAnalyzeResume() {
  const { apiClient } = useAuth();
  return useMutation({
    mutationFn: ({ resumeId, opportunityId }: { resumeId: string; opportunityId?: string }) =>
      apiClient.analyzeResume(resumeId, opportunityId),
  });
}

export function useGenerateResumeFromPassport() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload?: { title?: string; opportunityId?: string; customFocus?: string }) =>
      apiClient.generateResumeFromPassport(payload),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useUpdateResume() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      resumeId,
      title,
      masterContent,
    }: {
      resumeId: string;
      title?: string;
      masterContent?: Record<string, unknown>;
    }) => apiClient.updateResume(resumeId, { title, masterContent }),
    onSuccess: (_data, vars) => {
      invalidatePassportGraph(qc);
      void qc.invalidateQueries({ queryKey: ['resumeVersions', vars.resumeId] });
    },
  });
}

export function useDeleteResume() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (resumeId: string) => apiClient.deleteResume(resumeId),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useResumeVersions(resumeId: string | null) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: ['resumeVersions', resumeId],
    queryFn: () => apiClient.listResumeVersions(resumeId!),
    enabled: Boolean(user) && !loading && Boolean(resumeId),
  });
}

export function useTailorResume() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      resumeId,
      opportunityId,
      customFocus,
      candidateClaims,
    }: {
      resumeId: string;
      opportunityId: string;
      customFocus?: string;
      candidateClaims?: string[];
    }) => apiClient.tailorResume(resumeId, opportunityId, customFocus, candidateClaims),
    onSuccess: (_data, vars) => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.resumes });
      void qc.invalidateQueries({ queryKey: ['resumeVersions', vars.resumeId] });
    },
  });
}

export function useInterviewSessions() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.interviewSessions,
    queryFn: () => apiClient.listInterviewSessions(),
    enabled: Boolean(user) && !loading,
  });
}

export function useAnalyticsOverview() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.analyticsOverview,
    queryFn: () => apiClient.getAnalyticsOverview(),
    enabled: Boolean(user) && !loading,
  });
}

export function useAgentSessions() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.agentSessions,
    queryFn: () => apiClient.listAgentSessions(),
    enabled: Boolean(user) && !loading,
  });
}

export function useBrowserLogs() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.browserLogs,
    queryFn: () => apiClient.listBrowserLogs(),
    enabled: Boolean(user) && !loading,
  });
}

export function useAgentSessionDetail(sessionId: string | null) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: ['agentSessionDetail', sessionId],
    queryFn: () => apiClient.getAgentSession(sessionId!),
    enabled: Boolean(user) && !loading && Boolean(sessionId),
    refetchInterval: 3000,
  });
}

export function useRunAgentWorkflow() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof apiClient.runAgentWorkflow>[0]) =>
      apiClient.runAgentWorkflow(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.agentSessions });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.approvals });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.browserLogs });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.resumes });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.interviewSessions });
    },
  });
}

export function useCommandAgentSession() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      action,
      command,
      language = 'en',
    }: {
      sessionId: string;
      action: 'query' | 'pause' | 'resume';
      command?: string;
      language?: string;
    }) => apiClient.commandAgentSession(sessionId, { action, command, language }),
    onSuccess: (_data, variables) => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.agentSessions });
      void qc.invalidateQueries({ queryKey: ['agentSessionDetail', variables.sessionId] });
    },
  });
}

export function useEducation() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.education,
    queryFn: () => apiClient.listEducation(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useAddEducation() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: EducationCreatePayload) => apiClient.addEducation(payload),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useDeleteEducation() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (educationId: string) => apiClient.deleteEducation(educationId),
    onSuccess: () => {
      invalidatePassportGraph(qc);
    },
  });
}

export function useRoleUpgradeRequests() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.roleRequests,
    queryFn: () => apiClient.listRoleUpgradeRequests(),
    enabled: Boolean(user) && !loading,
  });
}

export function useRequestRoleUpgrade() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof apiClient.requestRoleUpgrade>[0]) =>
      apiClient.requestRoleUpgrade(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.userProfile });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.roleRequests });
    },
  });
}

export function useSandboxCompanies() {
  const { apiClient } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.sandboxCompanies,
    queryFn: () => apiClient.listSandboxCompanies(),
  });
}

export function useSandboxCompany(slug: string) {
  const { apiClient } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.sandboxCompany(slug),
    queryFn: () => apiClient.getSandboxCompany(slug),
    enabled: Boolean(slug),
  });
}

export function useSubmitSandboxApplication() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof apiClient.submitSandboxApplication>[0]) =>
      apiClient.submitSandboxApplication(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.applications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.notifications });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.analyticsOverview });
    },
  });
}

export function useOlostepMetrics(enabled: boolean = true) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.olostepMetrics,
    queryFn: () => apiClient.getOlostepMetrics(),
    enabled: Boolean(user) && !loading && enabled,
  });
}

export function useOlostepControlStatus(enabled: boolean = true) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.olostepControlStatus,
    queryFn: () => apiClient.getOlostepControlStatus(),
    enabled: Boolean(user) && !loading && enabled,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === 'QUEUED' || status === 'RUNNING' ? 2500 : false;
    },
  });
}

export function useStartOlostepManualRun() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: OlostepManualRunPayload) => apiClient.startOlostepManualRun(payload),
    onSuccess: (data) => {
      qc.setQueryData(QUERY_KEYS.olostepControlStatus, data);
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepControlStatus });
    },
  });
}

export function useCancelOlostepManualRun() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiClient.cancelOlostepManualRun(),
    onSuccess: (data) => {
      qc.setQueryData(QUERY_KEYS.olostepControlStatus, data);
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepControlStatus });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepMetrics });
    },
  });
}

export function useVerifyOpportunitiesFreshness() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (limit?: number) => apiClient.verifyRealOpportunitiesFreshness(limit),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['opportunities'] });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.olostepMetrics });
    },
  });
}

export function useVoiceSessions() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.voiceSessions,
    queryFn: () => apiClient.listVoiceSessions(),
    enabled: Boolean(user) && !loading,
  });
}

export function useTranscribeSpeech() {
  const { apiClient } = useAuth();
  return useMutation({
    mutationFn: (payload: {
      audioBlob: Blob;
      language?: IndianLanguage | 'hinglish' | 'auto';
      mode?: string;
      filename?: string;
    }) =>
      apiClient.transcribeSpeech(payload.audioBlob, {
        language: payload.language,
        mode: payload.mode,
        filename: payload.filename,
      }),
  });
}

export function useSynthesizeSpeech() {
  const { apiClient } = useAuth();
  return useMutation({
    mutationFn: (payload: VoiceSynthesizeRequest) => apiClient.synthesizeSpeech(payload),
  });
}

export function useVoicePassportTurn() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: VoicePassportTurnRequest) => apiClient.voicePassportTurn(payload),
    onSuccess: (data) => {
      if (data.canonicalPassport) {
        qc.setQueryData(QUERY_KEYS.canonicalPassport, data.canonicalPassport);
      }
      if (data.savedToDatabase) {
        invalidatePassportGraph(qc);
      }
    },
  });
}

export function useTranslateCanonicalPassport(language: IndianLanguage, enabled: boolean = true) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: ['canonicalPassportTranslation', language],
    queryFn: () => apiClient.translateCanonicalPassport(language),
    enabled: Boolean(user) && !loading && enabled,
    staleTime: 60_000,
    retry: false,
  });
}

export function useCreateInterviewSession() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { targetRole: string; language?: string }) =>
      apiClient.createInterviewSession(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.interviewSessions });
    },
  });
}

export function useSubmitInterviewResponse() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      payload,
    }: {
      sessionId: string;
      payload: InterviewRespondPayload;
    }) => apiClient.submitInterviewResponse(sessionId, payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.interviewSessions });
    },
  });
}

export function useConversations() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.conversations,
    queryFn: () => apiClient.listConversations(),
    enabled: Boolean(user) && !loading,
  });
}

export function useWatchtowerMonitors() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.monitors,
    queryFn: () => apiClient.listWatchtowerMonitors(),
    enabled: Boolean(user) && !loading,
  });
}

export function useCreateWatchtowerMonitor() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof apiClient.createWatchtowerMonitor>[0]) =>
      apiClient.createWatchtowerMonitor(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.monitors });
    },
  });
}

export function useUpdateWatchtowerMonitor() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      monitorId,
      payload,
    }: {
      monitorId: string;
      payload: Parameters<typeof apiClient.updateWatchtowerMonitor>[1];
    }) => apiClient.updateWatchtowerMonitor(monitorId, payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.monitors });
    },
  });
}

export function useDeleteWatchtowerMonitor() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (monitorId: string) => apiClient.deleteWatchtowerMonitor(monitorId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.monitors });
    },
  });
}

export function useUserPreferences() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.userPreferences,
    queryFn: () => apiClient.getMyPreferences(),
    enabled: Boolean(user) && !loading,
  });
}

export function useUpdateUserPreferences() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: UserPreferencesUpdatePayload) => apiClient.updateMyPreferences(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.userPreferences });
    },
  });
}

export function useCompanyVerification() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.companyVerification,
    queryFn: () => apiClient.getCompanyVerification(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useCompanyOpportunities() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.companyOpportunities,
    queryFn: () => apiClient.listCompanyOpportunities(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useRegisterCompanyWorkspace() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CompanyRegisterPayload) => apiClient.registerCompanyWorkspace(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.userProfile });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companyVerification });
    },
  });
}

export function useSubmitCompanyVerification() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CompanyVerificationUpsertPayload) =>
      apiClient.submitCompanyVerification(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.userProfile });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companyVerification });
    },
  });
}

export function useUploadCompanyVerificationDoc() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      file: File;
      documentType: CompanyVerificationDocType;
    }) => apiClient.uploadCompanyVerificationDocument(payload.file, payload.documentType),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companyVerification });
    },
  });
}

export function useAdminCompanyVerifications(statusFilter?: string) {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.adminCompanyVerifications(statusFilter),
    queryFn: () => apiClient.listAdminCompanyVerifications(statusFilter),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useReviewAdminCompanyVerification() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      organizationId: string;
      decisionStatus: 'UNDER_REVIEW' | 'VERIFIED' | 'REJECTED' | 'NEEDS_MORE_INFORMATION';
      reviewNotes?: string;
      rejectionReason?: string;
    }) =>
      apiClient.reviewAdminCompanyVerification(payload.organizationId, {
        decisionStatus: payload.decisionStatus,
        reviewNotes: payload.reviewNotes,
        rejectionReason: payload.rejectionReason,
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['adminCompanyVerifications'] });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.companyVerification });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.userProfile });
    },
  });
}

export function useMyUniversityConsent() {
  const { user, apiClient, loading } = useAuth();
  return useQuery({
    queryKey: QUERY_KEYS.universityConsent,
    queryFn: () => apiClient.getMyUniversityConsent(),
    enabled: Boolean(user) && !loading,
    retry: false,
  });
}

export function useUpdateMyUniversityConsent() {
  const { apiClient } = useAuth();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Parameters<typeof apiClient.updateMyUniversityConsent>[0]) =>
      apiClient.updateMyUniversityConsent(payload),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.universityConsent });
      void qc.invalidateQueries({ queryKey: QUERY_KEYS.universityOverview });
      void qc.invalidateQueries({ queryKey: ['universityStudents'] });
      void qc.invalidateQueries({ queryKey: ['universityApplications'] });
    },
  });
}
