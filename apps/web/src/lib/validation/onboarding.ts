export interface OnboardingStepInput {
  fullName: string;
  collegeName: string;
  branch: string;
  cgpa: number | string;
}

/**
 * Validate required fields for a given Onboarding wizard step cleanly before advancing.
 */
export function validateOnboardingStep(step: number, input: OnboardingStepInput): string | null {
  if (step === 2) {
    if (!input.fullName.trim()) {
      return 'Enter your full name before continuing.';
    }
    if (!input.collegeName.trim()) {
      return 'Enter your college or university name before continuing.';
    }
    if (!input.branch.trim()) {
      return 'Enter your branch or major before continuing.';
    }
    const rawCgpa = typeof input.cgpa === 'string' ? input.cgpa.trim() : String(input.cgpa);
    const parsedCgpa = rawCgpa === '' ? Number.NaN : Number(rawCgpa);
    if (!Number.isFinite(parsedCgpa) || parsedCgpa < 0 || parsedCgpa > 10) {
      return 'Current CGPA / Percentage must be between 0.0 and 10.0.';
    }
  }
  return null;
}
