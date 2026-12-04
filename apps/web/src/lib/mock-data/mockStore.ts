import { create } from 'zustand';
import type { IndianLanguage } from '@opportunity-os/shared-types';
import type { StudentFullData } from './students';

export type UserRole = 'student' | 'company' | 'university' | 'admin';

export interface MockStoreState {
  // Active UI workspace preference (authenticated role & language hydrate from PostgreSQL)
  userRole: UserRole;
  setUserRole: (role: UserRole) => void;

  // Ephemeral UI draft holder during unauthenticated landing preview (never used when API data loads)
  studentProfile: StudentFullData | null;
  updateStudentProfile: (updates: Partial<StudentFullData>) => void;

  // Global Voice & Indic AI Assistant Drawer UI state
  isVoiceAssistantOpen: boolean;
  setIsVoiceAssistantOpen: (open: boolean) => void;
  isVoiceListening: boolean;
  setIsVoiceListening: (listening: boolean) => void;
  voiceTranscript: string;
  setVoiceTranscript: (text: string) => void;
  voiceAiResponse: string;
  setVoiceAiResponse: (text: string) => void;
  activeLanguage: IndianLanguage;
  setActiveLanguage: (lang: IndianLanguage) => void;
}

export const useMockStore = create<MockStoreState>((set) => ({
  userRole: 'student',
  setUserRole: (role) => set({ userRole: role }),

  studentProfile: null,
  updateStudentProfile: (updates) =>
    set((state) => ({
      studentProfile: state.studentProfile ? { ...state.studentProfile, ...updates } : null,
    })),

  isVoiceAssistantOpen: false,
  setIsVoiceAssistantOpen: (open) => set({ isVoiceAssistantOpen: open }),
  isVoiceListening: false,
  setIsVoiceListening: (listening) => set({ isVoiceListening: listening }),
  voiceTranscript: '',
  setVoiceTranscript: (text) => set({ voiceTranscript: text }),
  voiceAiResponse: '',
  setVoiceAiResponse: (text) => set({ voiceAiResponse: text }),
  activeLanguage: 'en',
  setActiveLanguage: (lang) => set({ activeLanguage: lang }),
}));
