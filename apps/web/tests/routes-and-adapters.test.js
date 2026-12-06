import test from 'node:test';
import assert from 'node:assert';
import { MOCK_OPPORTUNITIES, MOCK_ELIGIBILITY_CACHE } from '../src/lib/mock-data/opportunities.ts';
import { CURRENT_STUDENT, MOCK_CANDIDATES } from '../src/lib/mock-data/students.ts';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { validateOnboardingStep } from '../src/lib/validation/onboarding.ts';

test('Mock opportunities dataset is robust and adheres to NexteRaS schema', () => {
  assert.ok(MOCK_OPPORTUNITIES.length >= 6, 'Must provide at least 6 ingested opportunities');

  for (const opp of MOCK_OPPORTUNITIES) {
    assert.ok(opp.id, 'Opportunity must have an ID');
    assert.ok(opp.title, 'Opportunity must have a title');
    assert.ok(opp.organization, 'Opportunity must have an organization');
    assert.ok(opp.location, 'Opportunity must have a location');
    assert.ok(opp.stipendOrSalary, 'Opportunity must have stipend/salary');
    assert.ok(Array.isArray(opp.requiredSkills) && opp.requiredSkills.length > 0, 'Must have required skills');
    assert.ok(Array.isArray(opp.eligibleBatches) && opp.eligibleBatches.length > 0, 'Must have eligible batches');
  }
});

test('Student Career Passport data adheres to AICTE / UGC verification standard', () => {
  assert.strictEqual(CURRENT_STUDENT.id, 'std-sanju-01');
  assert.ok(CURRENT_STUDENT.cgpa >= 8.0, 'Student CGPA must be verified');
  assert.ok(CURRENT_STUDENT.careerPassportId.startsWith('PASSPORT-'), 'Must have canonical passport ID');
  assert.ok(CURRENT_STUDENT.verifiedCredentials.length >= 3, 'Must have at least 3 verified credentials');

  const aicte = CURRENT_STUDENT.verifiedCredentials.find((c) => c.verificationSource === 'AICTE');
  assert.ok(aicte, 'Must have AICTE accreditation badge');
});

test('Mock candidate database provides pre-screened talent across colleges', () => {
  assert.ok(MOCK_CANDIDATES.length >= 3, 'Must provide at least 3 student profiles');
  const colleges = MOCK_CANDIDATES.map((c) => c.collegeName);
  assert.ok(colleges.some((c) => c.includes('NIT')), 'Must include NIT');
  assert.ok(colleges.some((c) => c.includes('IIIT')), 'Must include IIIT');
  assert.ok(colleges.some((c) => c.includes('IIT')), 'Must include IIT');
});

test('Explainable match breakdown provides deterministic pre-checks and skill overlap', () => {
  const match = MOCK_ELIGIBILITY_CACHE['opp-ai4bharat-01'];
  assert.ok(match, 'AI4Bharat match cache must exist');
  assert.strictEqual(match.isEligible, true);
  assert.ok(match.score >= 90, 'Score must be >= 90%');
  assert.strictEqual(match.deterministicChecks.batchMatched, true);
  assert.strictEqual(match.deterministicChecks.degreeMatched, true);
  assert.strictEqual(match.deterministicChecks.cgpaMatched, true);
  assert.ok(match.skillOverlap.matchedSkills.length > 0);
});

test('Onboarding step 2 validation requires college, fullName, branch, and valid CGPA', async () => {
  assert.equal(
    validateOnboardingStep(2, { fullName: '', collegeName: 'BVRIT', branch: 'CSE', cgpa: 8.5 }),
    'Enter your full name before continuing.'
  );
  assert.equal(
    validateOnboardingStep(2, { fullName: 'Sanjay', collegeName: '  ', branch: 'CSE', cgpa: 8.5 }),
    'Enter your college or university name before continuing.'
  );
  assert.equal(
    validateOnboardingStep(2, { fullName: 'Sanjay', collegeName: 'BVRIT', branch: 'CSE', cgpa: 11 }),
    'Current CGPA / Percentage must be between 0.0 and 10.0.'
  );
  assert.equal(
    validateOnboardingStep(2, { fullName: 'Sanjay', collegeName: 'BVRIT', branch: 'CSE', cgpa: 8.5 }),
    null
  );
  assert.equal(
    validateOnboardingStep(2, { fullName: 'Sanjay', collegeName: 'BVRIT', branch: 'CSE', cgpa: '8.50' }),
    null
  );
  assert.equal(
    validateOnboardingStep(2, { fullName: 'Sanjay', collegeName: 'BVRIT', branch: 'CSE', cgpa: '' }),
    'Current CGPA / Percentage must be between 0.0 and 10.0.'
  );

  const { readFileSync } = await import('node:fs');
  const { resolve } = await import('node:path');
  const roleSource = readFileSync(
    resolve(process.cwd(), 'src/app/role-selection/page.tsx'),
    'utf8'
  );
  const resumeSource = readFileSync(
    resolve(process.cwd(), 'src/app/resume/page.tsx'),
    'utf8'
  );
  assert.match(roleSource, /useRoleUpgradeRequests/);
  assert.match(roleSource, /Active Role:/);
  assert.match(resumeSource, /useDeleteResume/);
  assert.match(resumeSource, /if \(!activeResume \|\| editing\) return;/);
  assert.match(resumeSource, /tailored_summary:\s*trimmedSummary/);

  const oppsListSource = readFileSync(
    resolve(process.cwd(), 'src/app/opportunities/page.tsx'),
    'utf8'
  );
  const oppDetailSource = readFileSync(
    resolve(process.cwd(), 'src/app/opportunities/[id]/page.tsx'),
    'utf8'
  );
  assert.match(oppsListSource, /Load More Opportunities/);
  assert.match(oppsListSource, /id="filter-city"/);
  assert.match(oppsListSource, /id="filter-category"/);
  assert.match(oppsListSource, /\[ LIVE WEB INTELLIGENCE \]/);
  assert.match(oppsListSource, /userProfile\?\.userRole === 'admin'/);
  assert.doesNotMatch(oppsListSource, /autoSyncedRef|runLiveOlostepResearch|Discover Fresh Real Roles/);
  assert.match(oppDetailSource, /Add to Calendar \(\.ics\)/);
  assert.match(oppDetailSource, /Deadline TBD/);

  const passportSource = readFileSync(
    resolve(process.cwd(), 'src/app/career-passport/page.tsx'),
    'utf8'
  );
  const interviewSource = readFileSync(
    resolve(process.cwd(), 'src/app/interview/page.tsx'),
    'utf8'
  );
  assert.match(passportSource, /id="passport-category"/);
  assert.match(passportSource, /name="passportCategory"/);
  assert.match(interviewSource, /latestFeedback\.strengths/);
  assert.match(interviewSource, /latestFeedback\.improvements/);

  const applicationsSource = readFileSync(
    resolve(process.cwd(), 'src/app/applications/page.tsx'),
    'utf8'
  );
  const sandboxApplySource = readFileSync(
    resolve(process.cwd(), 'src/app/sandbox/apply/[slug]/page.tsx'),
    'utf8'
  );
  const agentDataSource = readFileSync(
    resolve(process.cwd(), 'src/components/agent-control/agentData.ts'),
    'utf8'
  );
  assert.match(applicationsSource, /app\.latestApprovalId/);
  assert.match(applicationsSource, /Browser Execution Logs/);
  assert.doesNotMatch(applicationsSource, /\(\!opp \|\| opp\.opportunityEnvironment === 'simulation'/);
  assert.match(sandboxApplySource, /id="resume_id"/);
  assert.match(sandboxApplySource, /id="relocation_ok"/);
  assert.doesNotMatch(agentDataSource, /BGE Embeddings|format_ats_latex/);

  const companyCreateSource = readFileSync(
    resolve(process.cwd(), 'src/app/company/create/page.tsx'),
    'utf8'
  );
  assert.match(applicationsSource, /Playwright Post-Submit Screenshot/);
  assert.match(companyCreateSource, /requiresCompanyRole/);
});
