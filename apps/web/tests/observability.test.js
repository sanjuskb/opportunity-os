import test from 'node:test';
import assert from 'node:assert/strict';
import {
  getSharedSentryOptions,
  sanitizePostHogProperties,
  scrubSecretStrings,
  scrubSentryPayload,
  scrubUrlQueryParams,
} from '../src/lib/observability/sentry-scrub.ts';

test('scrubUrlQueryParams redacts sensitive auth/otp/token query values', () => {
  const cleaned = scrubUrlQueryParams(
    'http://localhost:3000/auth/callback?code=pkce-secret&token_hash=th-123&next=%2Foverview'
  );
  assert.equal(cleaned.includes('pkce-secret'), false);
  assert.equal(cleaned.includes('th-123'), false);
  assert.equal(cleaned.includes('next=%2Foverview'), true);
});

test('scrubSecretStrings redacts Bearer tokens, Sentry/PostHog/JWT strings', () => {
  const raw =
    'Authorization Bearer super.secret.jwt sntryh_abcdef123456 phc_abcdef123456 eyJhbGciOiJIUzI1NiJ9.aaa.bbb';
  const scrubbed = scrubSecretStrings(raw);
  assert.equal(scrubbed.includes('super.secret.jwt'), false);
  assert.equal(scrubbed.includes('sntryh_'), false);
  assert.equal(scrubbed.includes('phc_'), false);
  assert.equal(scrubbed.includes('eyJhbGci'), false);
});

test('scrubSentryPayload strips PII, cookies, request bodies, and sensitive extras', () => {
  const payload = {
    request: {
      url: 'http://localhost:3000/login?otp=999999&tab=password',
      headers: {
        authorization: 'Bearer secret-token',
        cookie: 'sb-access=xyz',
        'content-type': 'application/json',
      },
      cookies: { sb: 'secret' },
      data: { password: 'Password123!' },
      query_string: 'token=abc&tab=password',
    },
    user: {
      id: 'user-uuid-1',
      email: 'student@bvrit.ac.in',
      ip_address: '127.0.0.1',
    },
    extra: {
      rawText: 'Confidential resume details',
      transcript: 'Confidential voice transcript',
      safeCount: 5,
    },
    exception: {
      values: [
        {
          type: 'Error',
          value: 'Failed with Bearer token_abc_123 for student@bvrit.ac.in',
          stacktrace: { frames: [{ filename: 'page.tsx', vars: { secret: '123' } }] },
        },
      ],
    },
  };

  const out = scrubSentryPayload(payload);
  assert.equal('data' in out.request, false);
  assert.equal('cookies' in out.request, false);
  assert.equal(out.request.headers.authorization, '[Filtered]');
  assert.equal(out.request.headers.cookie, '[Filtered]');
  assert.equal(out.request.headers['content-type'], 'application/json');
  assert.equal(out.request.url.includes('999999'), false);
  assert.equal(out.request.query_string.includes('abc'), false);
  assert.deepEqual(out.user, { id: 'user-uuid-1' });
  assert.equal(out.extra.rawText, '[Filtered]');
  assert.equal(out.extra.transcript, '[Filtered]');
  assert.equal(out.extra.safeCount, 5);
  assert.equal(out.exception.values[0].value.includes('token_abc_123'), false);
  assert.equal(out.exception.values[0].value.includes('student@bvrit.ac.in'), false);
  assert.equal('vars' in out.exception.values[0].stacktrace.frames[0], false);
});

test('sanitizePostHogProperties preserves PostHog project token while stripping user PII and secrets', () => {
  const out = sanitizePostHogProperties({
    token: 'phc_dummyProjectTokenValue123',
    email: 'student@bvrit.ac.in',
    password: 'Password123!',
    rawText: 'Confidential resume',
    $current_url: 'http://127.0.0.1:3000/login?otp=123456&tab=password',
    $ip: '203.0.113.10',
    $set: {
      role: 'student',
      preferredLanguage: 'en',
      phone: '+919999999999',
    },
    environment: 'development',
  });

  assert.equal(out.token, 'phc_dummyProjectTokenValue123');
  assert.equal('email' in out, false);
  assert.equal('password' in out, false);
  assert.equal('rawText' in out, false);
  assert.equal('$ip' in out, false);
  assert.equal(String(out.$current_url).includes('123456'), false);
  assert.equal(out.environment, 'development');
  assert.deepEqual(out.$set, { role: 'student', preferredLanguage: 'en' });

  const badTokenOut = sanitizePostHogProperties({ token: 'user-jwt-secret', safeFlag: true });
  assert.equal('token' in badTokenOut, false);
  assert.equal(badTokenOut.safeFlag, true);
});

test('getSharedSentryOptions separates Vercel preview/production environments and commit releases', () => {
  const prevEnv = process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT;
  const prevVercelEnv = process.env.VERCEL_ENV;
  const prevSha = process.env.VERCEL_GIT_COMMIT_SHA;
  const prevRel = process.env.NEXT_PUBLIC_APP_RELEASE;
  try {
    delete process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT;
    delete process.env.NEXT_PUBLIC_APP_RELEASE;
    process.env.VERCEL_ENV = 'preview';
    process.env.VERCEL_GIT_COMMIT_SHA = 'abcdef1234567890';
    const previewOpts = getSharedSentryOptions();
    assert.equal(previewOpts.environment, 'preview');
    assert.equal(previewOpts.release, 'nexteras-web@abcdef123456');
    assert.equal(previewOpts.tracesSampleRate, 0.0);

    process.env.VERCEL_ENV = 'production';
    const prodOpts = getSharedSentryOptions();
    assert.equal(prodOpts.environment, 'production');
    assert.equal(prodOpts.tracesSampleRate, 0.1);
  } finally {
    if (prevEnv === undefined) delete process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT;
    else process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT = prevEnv;
    if (prevVercelEnv === undefined) delete process.env.VERCEL_ENV;
    else process.env.VERCEL_ENV = prevVercelEnv;
    if (prevSha === undefined) delete process.env.VERCEL_GIT_COMMIT_SHA;
    else process.env.VERCEL_GIT_COMMIT_SHA = prevSha;
    if (prevRel === undefined) delete process.env.NEXT_PUBLIC_APP_RELEASE;
    else process.env.NEXT_PUBLIC_APP_RELEASE = prevRel;
  }
});

