import test from 'node:test';
import assert from 'node:assert';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { APP_CONFIG } from '@opportunity-os/shared-config';
import { CURRENT_STUDENT, MOCK_CANDIDATES } from '../src/lib/mock-data/students.ts';
import { PASSPORT_LOCALIZED_LABELS } from '../src/lib/i18n/passportLabels.ts';

test('Passport localized labels cover all 9 supported Indian languages cleanly', () => {
  assert.strictEqual(APP_CONFIG.SUPPORTED_LANGUAGES.length, 9);
  for (const lang of APP_CONFIG.SUPPORTED_LANGUAGES) {
    const labels = PASSPORT_LOCALIZED_LABELS[lang.code];
    assert.ok(labels, `Missing passport localized labels for ${lang.code}`);
    assert.ok(labels.pageTitle.length > 0);
    assert.ok(labels.voiceBuilderTitle.length > 0);
    assert.ok(labels.startVoiceOnboarding.length > 0);
  }
});

test('Demo student fixtures strictly contain fictional non-personal contact info', () => {
  const all = [CURRENT_STUDENT, ...MOCK_CANDIDATES];
  for (const stu of all) {
    assert.match(stu.email, /@example\.com$/i, `Unexpected non-demo email ${stu.email}`);
    assert.ok(
      stu.phone.startsWith('+91 90000 0000'),
      `Phone must use fictional +91 90000 0000x series, got ${stu.phone}`
    );
    assert.ok(!stu.email.includes('bvrit') && !stu.email.includes('gmail'));
  }
});

test('Frontend voice passport, spoken interview, receipt validation, and privacy controls are wired cleanly', () => {
  const root = process.cwd();
  const builderSrc = readFileSync(
    resolve(root, 'src/components/voice/VoicePassportBuilder.tsx'),
    'utf8'
  );
  assert.match(builderSrc, /SarvamAudioRecorder/);
  assert.match(builderSrc, /describeMicrophoneError/);
  assert.match(builderSrc, /confirmPending/);
  assert.match(builderSrc, /useVoicePassportTurn/);

  const passportSrc = readFileSync(resolve(root, 'src/app/career-passport/page.tsx'), 'utf8');
  assert.match(passportSrc, /VoicePassportBuilder/);
  assert.match(passportSrc, /useTranslateCanonicalPassport/);
  assert.match(passportSrc, /maskPhoneDisplay/);
  assert.match(passportSrc, /viewCanonicalOriginal/);

  const interviewSrc = readFileSync(resolve(root, 'src/app/interview/page.tsx'), 'utf8');
  assert.match(interviewSrc, /SarvamAudioRecorder/);
  assert.match(interviewSrc, /useTranscribeSpeech/);
  assert.match(interviewSrc, /useSynthesizeSpeech/);
  assert.match(interviewSrc, /inputMode:\s*isVoice\s*\?\s*'voice'\s*:\s*'text'/);
  assert.match(interviewSrc, /technicalCorrectness/);

  const applicationsSrc = readFileSync(resolve(root, 'src/app/applications/page.tsx'), 'utf8');
  assert.match(applicationsSrc, /maskPacketFieldValue/);
  assert.match(applicationsSrc, /useVerifyManualApplicationReceipt/);
  assert.match(applicationsSrc, /Verified Receipt:/);

  const oppsSrc = readFileSync(resolve(root, 'src/app/opportunities/page.tsx'), 'utf8');
  assert.match(oppsSrc, /discoveryMeta/);
  assert.match(oppsSrc, /pipelineMode/);

  const layoutSrc = readFileSync(
    resolve(root, 'src/components/dashboard/DashboardLayout.tsx'),
    'utf8'
  );
  assert.ok(
    !layoutSrc.includes('studentProfile?.collegeName || user?.email'),
    'Dashboard sidebar must not fall back to exposing raw user email'
  );
});
