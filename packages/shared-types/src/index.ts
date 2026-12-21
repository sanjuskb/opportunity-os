/**
 * Canonical domain types for NexteRaS (Opportunity OS)
 */

export type IndianLanguage =
  | 'en'
  | 'hi'
  | 'te'
  | 'ta'
  | 'kn'
  | 'ml'
  | 'bn'
  | 'mr'
  | 'gu';

export type OpportunityType =
  | 'internship'
  | 'full_time'
  | 'scholarship'
  | 'hackathon'
  | 'fellowship'
  | 'government_scheme';

export type ApplicationStatus =
  | 'discovered'
  | 'saved'
  | 'evaluating'
  | 'eligible'
  | 'ineligible'
  | 'drafting'
  | 'ready_for_review'
  | 'approved'
  | 'submission_initiated'
  | 'submitted'
  | 'receipt_verified'
  | 'failed'
  | 'requires_manual_completion'
  | 'rejected'
  | 'accepted';

export type CompanyVerificationStatus =
  | 'NOT_SUBMITTED'
  | 'PENDING_REVIEW'
  | 'UNDER_REVIEW'
  | 'VERIFIED'
  | 'REJECTED'
  | 'NEEDS_MORE_INFORMATION';

export type CompanyVerificationDocType =
  | 'COI_MCA21'
  | 'GST_CERTIFICATE'
  | 'UDYAM_CERTIFICATE'
  | 'DOMAIN_PROOF'
  | 'AUTHORIZED_REP_ID'
  | 'OTHER';

export interface UserProfile {
  userId: string;
  email: string;
  fullName?: string | null;
  avatarUrl?: string | null;
  preferredLanguage: string;
  userRole?: 'student' | 'company' | 'university' | 'admin';
  roleVerificationStatus?: string;
  verifiedOrganizationId?: string | null;
  verifiedOrganizationName?: string | null;
  companyVerificationStatus?: CompanyVerificationStatus | null;
  verifiedUniversityName?: string | null;
  onboardingCompleted?: boolean;
  onboardingCompletedAt?: string | null;
  supabaseRole: string;
}

export interface RoleUpgradeRequestRecord {
  id: string;
  userId: string;
  requestedRole: 'company' | 'university';
  organizationName: string;
  workEmail: string;
  verificationEvidence?: string | null;
  status: 'pending' | 'approved' | 'rejected';
  reviewedAt?: string | null;
  createdAt?: string | null;
}

export interface EducationItem {
  id: string;
  institution: string;
  degree: string;
  fieldOfStudy: string;
  startYear: number;
  endYear?: number | null;
  score?: string | null;
}

export interface ApiStudentProfile {
  id: string;
  userId: string;
  collegeName: string;
  degree: string;
  branch: string;
  graduationYear: number;
  cgpa?: number | null;
  state?: string | null;
  bio?: string | null;
  currentAcademicYear?: number | null;
  activeBacklogs?: number;
  experienceMonths?: number;
  citizenship?: string | null;
  skills?: string[];
  preferredLocations?: string[];
  openToRelocate?: boolean;
  phone?: string | null;
  linkedinUrl?: string | null;
  githubUrl?: string | null;
  portfolioUrl?: string | null;
  interests?: string[];
  careerGoals?: string | null;
  preferredRoles?: string[];
  preferredIndustries?: string[];
  languages?: string[];
  education: EducationItem[];
}

export interface StudentProfile {
  id: string;
  userId: string;
  fullName: string;
  email: string;
  phone?: string;
  collegeName: string;
  degree: string;
  branch: string;
  graduationYear: number;
  cgpa?: number;
  state: string;
  preferredLanguage: IndianLanguage;
  skills: string[];
  createdAt: string;
  updatedAt: string;
}

export interface StudentProfileUpsertPayload {
  collegeName: string;
  degree: string;
  branch: string;
  graduationYear: number;
  cgpa?: number | null;
  state?: string | null;
  bio?: string | null;
  currentAcademicYear?: number | null;
  activeBacklogs?: number | null;
  experienceMonths?: number | null;
  citizenship?: string | null;
  skills?: string[];
  preferredLocations?: string[];
  openToRelocate?: boolean;
  phone?: string | null;
  linkedinUrl?: string | null;
  githubUrl?: string | null;
  portfolioUrl?: string | null;
  interests?: string[];
  careerGoals?: string | null;
  preferredRoles?: string[];
  preferredIndustries?: string[];
  languages?: string[];
}

export interface EducationCreatePayload {
  institution: string;
  degree: string;
  fieldOfStudy: string;
  startYear: number;
  endYear?: number | null;
  score?: string | null;
}

export interface CareerPassport {
  id: string;
  studentId: string;
  verifiedAchievements: Array<Record<string, unknown>>;
  coursework: Array<Record<string, unknown>>;
  certifications: Array<Record<string, unknown>>;
  projects: Array<Record<string, unknown>>;
  workExperience: Array<Record<string, unknown>>;
  lastUpdated?: string | null;
}

export interface CanonicalResumeSummary {
  id: string;
  title: string;
  updatedAt?: string | null;
}

export interface CanonicalCareerPassport {
  userId: string;
  email: string;
  fullName?: string | null;
  avatarUrl?: string | null;
  preferredLanguage: string;
  userRole: string;
  onboardingCompleted?: boolean;
  onboardingCompletedAt?: string | null;
  studentProfile?: ApiStudentProfile | null;
  education: EducationItem[];
  careerPassport?: CareerPassport | null;
  resumes: CanonicalResumeSummary[];
  completenessScore: number;
  missingSections: string[];
}

export type CanonicalCareerPassportPatchPayload = Partial<StudentProfileUpsertPayload> & {
  fullName?: string | null;
  avatarUrl?: string | null;
  preferredLanguage?: IndianLanguage;
  completeOnboarding?: boolean;
  universityConsentGranted?: boolean;
  universityConsentScope?: 'none' | 'academic_only' | 'academic_and_applications';
  projects?: Array<Record<string, unknown>>;
  certifications?: Array<Record<string, unknown>>;
  coursework?: Array<Record<string, unknown>>;
  verifiedAchievements?: Array<Record<string, unknown>>;
  workExperience?: Array<Record<string, unknown>>;
};

export interface Opportunity {
  id: string;
  title: string;
  organization: string;
  location: string;
  type: OpportunityType;
  description: string;
  stipendOrSalary?: string;
  deadline?: string;
  sourceUrl: string;
  sourceProvider: 'olostep' | 'crustdata' | 'manual' | 'direct_portal';
  retrievalTimestamp: string;
  requiredSkills: string[];
  eligibleBatches: number[];
  eligibleDegrees: string[];
  minCgpa?: number;
}

export interface ApiOpportunity {
  id: string;
  title: string;
  organization: string;
  location: string;
  type: string;
  description: string;
  stipendOrSalary?: string | null;
  deadline?: string | null;
  sourceUrl: string;
  sourceProvider: string;
  sourceType?: string;
  sourceDomain?: string | null;
  opportunityEnvironment?: 'real' | 'simulation';
  isSimulated?: boolean;
  simulationCompanyId?: string | null;
  applicationExecutionMode?: 'external_manual' | 'sandbox_autonomous' | 'internal_direct';
  verificationStatus?: string;
  verificationCheckedAt?: string | null;
  country?: string | null;
  state?: string | null;
  city?: string | null;
  workMode?: string | null;
  experienceLevel?: string | null;
  retrievalTimestamp?: string | null;
  isActive: boolean;
  requiredSkills: string[];
  eligibleBatches: number[];
  eligibleDegrees: string[];
  eligibleBranches: string[];
  eligibleAcademicYears?: number[];
  minCgpa?: number | null;
  maxActiveBacklogs?: number | null;
  minExperienceMonths?: number | null;
  allowedLocations?: string[];
  remoteAllowed?: boolean;
  requiredCitizenship?: string | null;
  preferredSkills?: string[];
  matchScore?: number | null;
  semanticScore?: number | null;
  isEligible?: boolean | null;
  matchReasons?: string[];
  matchedSkills?: string[];
  missingSkills?: string[];
}

export interface OpportunityDiscoveryMetadata {
  pipelineMode:
    | 'hybrid_semantic_pgvector'
    | 'hybrid_student_vector_fallback'
    | 'basic_sql_fallback';
  semanticAvailable: boolean;
  queryEmbedded: boolean;
  embeddingModelId?: string | null;
  embeddingModelVersion?: string | null;
  vectorHitsCount: number;
  sqlHitsCount: number;
  degradedReason?: string | null;
  olostepStatus?: string;
  crustdataEnrichedCount?: number;
}

export interface PaginatedOpportunities {
  items: ApiOpportunity[];
  nextCursor?: string | null;
  hasMore: boolean;
  discoveryMetadata?: OpportunityDiscoveryMetadata | null;
}

export interface EligibilityResult {
  opportunityId: string;
  isEligible: boolean;
  score: number; // 0 to 100
  deterministicChecks: {
    batchMatched: boolean;
    degreeMatched: boolean;
    cgpaMatched: boolean;
  };
  skillOverlap: {
    matchedSkills: string[];
    missingSkills: string[];
  };
  explanation: string;
}

export interface ApiEligibilityResult {
  opportunityId: string;
  studentId: string;
  isEligible: boolean;
  score: number;
  reasons: string[];
  missingSkills: string[];
  deterministicChecks?: {
    batchMatched: boolean;
    degreeMatched: boolean;
    cgpaMatched: boolean;
  };
  skillOverlap?: {
    matchedSkills: string[];
    missingSkills: string[];
  };
  explanation?: string;
}

export interface SubmissionReceiptRecord {
  id: string;
  receiptCode: string;
  applicationId: string;
  userId: string;
  opportunityId: string;
  environment: 'real_manual' | 'simulation';
  portalIdentifier: string;
  submissionStatus: string;
  evidenceReference?: string | null;
  integrityHash: string;
  issuedAt?: string | null;
  verifiedAt?: string | null;
  metadata?: Record<string, unknown>;
}

export interface ManualReceiptVerifyPayload {
  confirmationCode: string;
  portalUrl?: string | null;
  evidenceReference?: string | null;
}

export interface ApplicationRecord {
  id: string;
  userId: string;
  opportunityId: string;
  status: string;
  appliedAt?: string | null;
  submissionMethod: string;
  confirmationCode?: string | null;
  receiptId?: string | null;
  receiptVerifiedAt?: string | null;
  lastError?: string | null;
  receipt?: SubmissionReceiptRecord | null;
  createdAt?: string | null;
  opportunityTitle?: string | null;
  organizationName?: string | null;
  opportunityEnvironment?: string | null;
  isSimulated?: boolean | null;
  sourceUrl?: string | null;
  latestApprovalId?: string | null;
  latestApprovalStatus?: string | null;
}

export interface ApprovalRequest {
  id: string;
  sessionId: string;
  userId: string;
  opportunityId: string;
  actionType: string;
  payloadSummary: Record<string, unknown>;
  status: string;
  userDecisionAt?: string | null;
  rejectionReason?: string | null;
  createdAt?: string | null;
}

export interface ApprovalDecisionResult {
  approvalId: string;
  userId: string;
  opportunityId: string;
  status: string;
  userDecisionAt?: string | null;
  workflowResumed?: boolean;
  resumedStage?: string | null;
  submissionStatus?: string | null;
}

export interface AgentRunRequestPayload {
  query?: string;
  workflowType?: 'full_pipeline' | 'discovery' | 'resume_tailoring' | 'application_prepare';
  language?: IndianLanguage;
  targetOpportunityId?: string | null;
  portalUrl?: string | null;
  enableWebResearch?: boolean;
  runPlaywright?: boolean;
  maxCandidates?: number;
}

export interface AgentRunResult {
  sessionId: string;
  threadId: string;
  agentType: string;
  status: string;
  currentStage: string;
  checkpointerBackend: string;
  language: string;
  selectedOpportunityId?: string | null;
  applicationId?: string | null;
  approvalRequestId?: string | null;
  tailoredResumeId?: string | null;
  screenshotPath?: string | null;
  interviewSessionId?: string | null;
  rankedShortlist: Array<Record<string, unknown>>;
  skillGaps: string[];
  events: AgentEventRecord[];
  message: string;
}

export interface AgentSessionDetail {
  session: AgentSessionRecord;
  events: AgentEventRecord[];
}

export interface AgentCommandResult {
  sessionId: string;
  action: string;
  reply: string;
  isActive: boolean;
  event?: AgentEventRecord | null;
}

export interface NotificationItem {
  id: string;
  userId: string;
  title: string;
  message: string;
  type: string;
  isRead: boolean;
  createdAt?: string | null;
}

export interface ResumeRecord {
  id: string;
  userId: string;
  title: string;
  masterContent: Record<string, unknown>;
  storageBucket?: string | null;
  storagePath?: string | null;
  originalFilename?: string | null;
  mimeType?: string | null;
  fileSizeBytes?: number | null;
  fileSha256?: string | null;
  extractionStatus?: string | null;
  extractionConfidence?: number | null;
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface ResumeVersionRecord {
  id: string;
  resumeId: string;
  versionNumber: number;
  content: Record<string, unknown>;
  pdfUrl?: string | null;
  createdAt?: string | null;
}

export interface ResumeAnalyzeResult {
  resumeId: string;
  opportunityId?: string | null;
  completenessScore: number;
  extractedSkills: string[];
  matchedSkills: string[];
  missingSkills: string[];
  warnings: string[];
  recommendations: string[];
}

export interface ResumeCustomizationResult {
  id: string;
  resumeId: string;
  opportunityId: string;
  versionNumber: number;
  alignmentScore: number;
  tailoredContent: Record<string, unknown>;
  verifiedClaims: Array<Record<string, unknown>>;
  rejectedClaims: Array<Record<string, unknown>>;
  createdAt?: string | null;
}

export interface VoiceTicket {
  ticket: string;
  expiresAt: string;
  ttlSeconds: number;
}

export interface VoiceSessionRecord {
  id: string;
  userId: string;
  detectedLanguage: string;
  audioDurationSeconds: number;
  transcript?: string | null;
  status: string;
  createdAt?: string | null;
}

export interface AiChatResponse {
  conversationId: string;
  language: string;
  reply: string;
  provider: string;
  model: string;
  toolCalls: Array<Record<string, unknown>>;
}

export interface ConversationSummary {
  id: string;
  title: string;
  createdAt?: string | null;
}

export interface ConversationMessageRecord {
  id: string;
  role: string;
  content: string;
  language: string;
  createdAt?: string | null;
}

export interface ConversationDetail {
  id: string;
  title: string;
  createdAt?: string | null;
  messages: ConversationMessageRecord[];
}

export interface AutomationPrepareResult {
  applicationId: string;
  sessionId: string;
  status: string;
  approvalRequestId?: string | null;
  screenshotPath?: string | null;
  filledFields: Record<string, string>;
  logs: Array<Record<string, unknown>>;
  message: string;
}

export interface BrowserExecutionLogRecord {
  id: string;
  approvalRequestId?: string | null;
  sessionId: string;
  stepDescription: string;
  actionType: string;
  targetSelector?: string | null;
  screenshotUrl?: string | null;
  isSuccess: boolean;
  errorMessage?: string | null;
  executedAt?: string | null;
}

export interface AgentSessionRecord {
  id: string;
  userId: string;
  agentType: string;
  state: Record<string, unknown>;
  isActive: boolean;
  createdAt?: string | null;
}

export interface AgentEventRecord {
  id: string;
  sessionId: string;
  nodeName: string;
  eventType: string;
  payload: Record<string, unknown>;
  createdAt?: string | null;
}

export interface BackgroundJobStatus {
  jobId: string;
  jobType?: string | null;
  status: string;
  queuedInRedis: boolean;
  result?: unknown;
}

export interface InterviewEvaluationDimensions {
  relevance: number;
  clarity: number;
  technicalCorrectness: number;
  completeness: number;
  communicationQuality: number;
  structure: number;
}

export interface InterviewRespondPayload {
  questionIndex: number;
  answerText: string;
  inputMode?: 'text' | 'voice';
  audioDurationSeconds?: number | null;
  transcriptEdited?: boolean;
  sttProvider?: string | null;
  spokenLanguage?: string | null;
}

export interface InterviewSessionRecord {
  id: string;
  userId: string;
  targetRole: string;
  language: string;
  questions: Array<{ question: string; difficulty: string; idealPoints: string[] }>;
  responses: Array<
    Record<string, unknown> & {
      questionIndex?: number;
      answerText?: string;
      inputMode?: 'text' | 'voice';
      audioDurationSeconds?: number | null;
      transcriptEdited?: boolean;
      sttProvider?: string | null;
      spokenLanguage?: string | null;
    }
  >;
  feedback: Array<
    Record<string, unknown> & {
      questionIndex?: number;
      score?: number;
      summary?: string;
      strengths?: string[];
      improvements?: string[];
      dimensions?: InterviewEvaluationDimensions;
    }
  >;
  overallScore?: number | null;
  status: string;
  createdAt?: string | null;
}

export interface VoiceTranscribeResponse {
  transcript: string;
  detectedLanguage: string;
  sarvamLanguageCode?: string | null;
  provider: string;
  model: string;
  mode: string;
  latencyMs: number;
  requestId?: string | null;
}

export interface VoiceSynthesizeRequest {
  text: string;
  language?: IndianLanguage | 'hinglish';
  speaker?: string | null;
  sampleRate?: 8000 | 16000 | 22050 | 24000;
}

export interface VoiceSynthesizeResponse {
  audioBase64: string;
  mimeType: string;
  sampleRate: number;
  language: string;
  sarvamLanguageCode: string;
  provider: string;
  model: string;
  speaker: string;
  latencyMs: number;
}

export interface VoicePassportTurnRequest {
  message?: string;
  language: IndianLanguage;
  history?: Array<{ role: string; text: string }>;
  pendingUpdates?: Record<string, unknown>;
  pendingItems?: Array<Record<string, unknown>>;
  confirmPending?: boolean;
  autoSave?: boolean;
  includeAudio?: boolean;
}

export interface VoicePassportTurnResponse {
  assistantReply: string;
  language: string;
  extractedUpdates: Record<string, unknown>;
  pendingUpdates: Record<string, unknown>;
  pendingItems: Array<Record<string, unknown>>;
  savedToDatabase: boolean;
  needsConfirmation: boolean;
  clarificationNeeded?: string | null;
  missingFields: string[];
  canonicalPassport?: CanonicalCareerPassport | null;
  audioBase64?: string | null;
  audioMimeType?: string | null;
  ttsProvider?: string | null;
}

export interface PassportTranslateResponse {
  language: IndianLanguage;
  translated: boolean;
  displayContent: {
    language?: string;
    headlines?: Record<string, unknown>;
    bio?: string | null;
    careerGoals?: string | null;
    sectionLabels?: Record<string, string>;
    projects?: Array<Record<string, unknown>>;
    workExperience?: Array<Record<string, unknown>>;
    certifications?: Array<Record<string, unknown>>;
    verifiedAchievements?: Array<Record<string, unknown>>;
    coursework?: Array<Record<string, unknown>>;
    [key: string]: unknown;
  };
  canonicalPassport: CanonicalCareerPassport;
}

export interface AnalyticsOverview {
  totalOpportunities: number;
  totalApplications: number;
  applicationsByStatus: Record<string, number>;
  topSkills: Array<{ skill: string; count: number }>;
  topLocations: Array<{ location: string; count: number }>;
  recentEventsCount: number;
}

export interface RecruiterCandidateSummary {
  studentProfileId: string;
  fullName: string;
  collegeName: string;
  degree: string;
  branch: string;
  graduationYear: number;
  cgpa?: number | null;
  skills: string[];
  isVerified: boolean;
}

export interface CompanyApplicantItem {
  applicationId: string;
  opportunityId: string;
  opportunityTitle: string;
  candidateName: string;
  collegeName: string;
  cgpa?: number | null;
  status: string;
  createdAt?: string | null;
}

export interface FutureIntegrationNotice {
  key: string;
  label: string;
  status: string;
  description: string;
}

export interface CompanyVerificationDocument {
  id: string;
  organizationId: string;
  documentType: CompanyVerificationDocType;
  originalFilename: string;
  mimeType: string;
  fileSizeBytes: number;
  fileSha256: string;
  createdAt?: string | null;
}

export interface CompanyVerificationAuditLog {
  id: string;
  organizationId: string;
  actorUserId?: string | null;
  previousStatus?: string | null;
  newStatus: string;
  action: string;
  notes?: string | null;
  createdAt?: string | null;
}

export interface CompanyVerificationDetail {
  organizationId: string;
  companyName: string;
  domain?: string | null;
  officialDomain?: string | null;
  websiteUrl?: string | null;
  industry?: string | null;
  headcountRange?: string | null;
  companyType?: string | null;
  description?: string | null;
  registeredAddress?: string | null;
  cin?: string | null;
  gstin?: string | null;
  udyamNumber?: string | null;
  mca21RecordStatus?: string;
  domainVerified: boolean;
  authorizedRepName?: string | null;
  authorizedRepDesignation?: string | null;
  authorizedRepEmail?: string | null;
  authorizedRepPhone?: string | null;
  verificationStatus: CompanyVerificationStatus;
  isVerified: boolean;
  canPublishOpportunities: boolean;
  verificationNotes?: string | null;
  verificationReviewNotes?: string | null;
  rejectionReason?: string | null;
  verificationSubmittedAt?: string | null;
  verificationReviewedAt?: string | null;
  documents: CompanyVerificationDocument[];
  auditLogs: CompanyVerificationAuditLog[];
  futureIntegrations: FutureIntegrationNotice[];
}

export interface CompanyRegisterPayload {
  companyName: string;
  industry?: string;
  companyType?: string;
  websiteUrl?: string;
  authorizedRepName?: string;
  authorizedRepDesignation?: string;
  authorizedRepEmail?: string;
}

export interface CompanyVerificationUpsertPayload {
  companyName?: string;
  industry?: string;
  headcountRange?: string;
  companyType?: string;
  description?: string;
  registeredAddress?: string;
  cin?: string;
  gstin?: string;
  udyamNumber?: string;
  websiteUrl?: string;
  authorizedRepName?: string;
  authorizedRepDesignation?: string;
  authorizedRepEmail?: string;
  authorizedRepPhone?: string;
  verificationNotes?: string;
  submitForReview?: boolean;
}

export interface CompanyOpportunitySummary {
  id: string;
  title: string;
  organization: string;
  location: string;
  type: string;
  stipendOrSalary?: string | null;
  sourceUrl: string;
  isActive: boolean;
  createdAt?: string | null;
}

export interface UniversityInstitutionInfo {
  id?: string | null;
  name: string;
  shortName?: string | null;
  domain: string;
  city?: string | null;
  state?: string | null;
  isDemoMode: boolean;
  verificationStatus: string;
  disclaimer: string;
}

export interface UniversityOverview {
  institution: UniversityInstitutionInfo;
  totalStudents: number;
  affiliatedPendingConsentCount: number;
  verifiedStudents: number;
  activeApplications: number;
  submittedApplications: number;
  acceptedApplications: number;
  uniqueOpportunitiesApplied: number;
  departmentBreakdown: Array<{ department: string; students: number }>;
  applicationStatusBreakdown: Record<string, number>;
  topAppliedCompanies: Array<{ organization: string; applications: number }>;
  recentAuditEventsCount: number;
  futureIntegrations: FutureIntegrationNotice[];
}

export interface UniversityStudentItem {
  studentProfileId: string;
  fullName: string;
  collegeName: string;
  degree: string;
  branch: string;
  graduationYear: number;
  cgpa?: number | null;
  skills: string[];
  isVerified: boolean;
  affiliationStatus: string;
  consentScope: string;
  applicationsCount: number;
}

export interface UniversityStudentApplicationItem {
  applicationId: string;
  studentProfileId: string;
  studentName: string;
  branch: string;
  graduationYear: number;
  cgpa?: number | null;
  opportunityId: string;
  opportunityTitle: string;
  organizationName: string;
  opportunityType: string;
  opportunityEnvironment: string;
  status: string;
  appliedAt?: string | null;
  createdAt?: string | null;
}

export interface UniversityAuditLogItem {
  id: string;
  actorUserId: string;
  action: string;
  targetStudentProfileId?: string | null;
  filtersUsed: Record<string, unknown>;
  recordCount: number;
  createdAt?: string | null;
}

export interface UniversityConsentRecord {
  institutionId?: string | null;
  institutionName?: string | null;
  institutionDomain?: string | null;
  declaredCollegeName?: string | null;
  affiliationStatus: string;
  consentGranted: boolean;
  consentScope: 'none' | 'academic_only' | 'academic_and_applications';
  consentUpdatedAt?: string | null;
}

export interface OrganizationRecord {
  id: string;
  name: string;
  domain?: string | null;
  industry?: string | null;
  headcountRange?: string | null;
  fundingStage?: string | null;
  description?: string | null;
  hiringVelocityScore?: number | null;
  isVerified: boolean;
  verificationStatus?: CompanyVerificationStatus;
  lastEnrichedAt?: string | null;
}

export interface WatchtowerMonitor {
  id: string;
  userId: string;
  targetOrganization: string;
  criteria: Record<string, unknown>;
  isActive: boolean;
  createdAt?: string | null;
}

export interface MlHealthStatus {
  status: string;
  readiness: string;
  device: string;
  cuda_available: boolean;
  loaded_models: string[];
  registry_count: number;
  ml_available: boolean;
  details: Record<string, unknown>;
}

export interface OlostepMetricsRecord {
  totalCalls: number;
  byOperation: Record<string, number>;
  totalResultsFound: number;
  totalAccepted: number;
  totalFilteredNoise: number;
  avgLatencyMs: number;
  errorCount: number;
  recentLogs: Array<{
    operation: string;
    queryOrUrl: string;
    countryCode?: string | null;
    locationFilter?: string | null;
    httpStatus?: number | null;
    resultsFound: number;
    resultsAccepted: number;
    resultsFilteredNoise: number;
    latencyMs: number;
    createdAt?: string | null;
  }>;
}

export type OlostepControlStatusType =
  | 'OFF'
  | 'QUEUED'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export interface OlostepResearchRunSummary {
  id: string;
  jobId: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';
  query: string;
  initiatedBy: string;
  activatedAt: string;
  startedAt?: string | null;
  completedAt?: string | null;
  cancelRequestedAt?: string | null;
  providerCallsCount: number;
  creditsConsumed?: number | null;
  resultsDiscovered: number;
  resultsAccepted: number;
  resultsDuplicate: number;
  resultsRejected: number;
  failureReason?: string | null;
}

export interface OlostepControlStatusRecord {
  serverAllowed: boolean;
  providerConfigured: boolean;
  liveIntelligenceEnabled: boolean;
  scheduledCronEnabled: boolean;
  status: OlostepControlStatusType;
  cooldownRemainingSeconds: number;
  activeRun?: OlostepResearchRunSummary | null;
  lastRun?: OlostepResearchRunSummary | null;
  updatedAt?: string | null;
}

export interface OlostepManualRunPayload {
  query?: string;
  targetUrl?: string;
  country?: string;
  state?: string;
  city?: string;
  category?: string;
  workMode?: 'onsite' | 'hybrid' | 'remote';
  limit?: number;
  enrichCompanies?: boolean;
  idempotencyKey?: string;
}

export interface SimulationCompanyRecord {
  id: string;
  slug: string;
  name: string;
  tagline: string;
  description: string;
  industry: string;
  headquarters: string;
  logoSvgUrl?: string | null;
  bannerColor?: string | null;
  hiringAnnouncements: string[];
  simulationBadge: string;
  opportunities: ApiOpportunity[];
}

export interface SandboxSubmissionResult {
  applicationId: string;
  opportunityId: string;
  simulationCompanyName: string;
  confirmationCode: string;
  status: string;
  submittedAt: string;
  resumeFilename?: string | null;
  questionnaireSummary?: Record<string, unknown>;
}

export type OAuthProviderId = 'google' | 'github' | 'linkedin_oidc';

export type NotificationFrequency = 'instant' | 'daily' | 'weekly' | 'none';

export interface UserPreferences {
  preferredRoles: string[];
  preferredLocations: string[];
  remoteOnly: boolean;
  minStipend: number;
  notificationFrequency: NotificationFrequency;
  emailDigest: boolean;
  emailUrgent: boolean;
  whatsappUrgent: boolean;
  whatsappVerified: boolean;
  calendarInvites: boolean;
  timezone: string;
  quietHoursStart: number;
  quietHoursEnd: number;
  unsubscribedAll: boolean;
}

export interface UserPreferencesUpdatePayload {
  preferredRoles?: string[];
  preferredLocations?: string[];
  remoteOnly?: boolean;
  minStipend?: number;
  notificationFrequency?: NotificationFrequency;
  emailDigest?: boolean;
  emailUrgent?: boolean;
  whatsappUrgent?: boolean;
  whatsappPhone?: string | null;
  calendarInvites?: boolean;
  timezone?: string;
  quietHoursStart?: number;
  quietHoursEnd?: number;
  unsubscribedAll?: boolean;
}
