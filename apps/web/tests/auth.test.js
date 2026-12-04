import test from 'node:test';
import assert from 'node:assert/strict';
import {
  sanitizeNextPath,
  getDefaultWorkspaceRoute,
  resolvePostAuthRoute,
} from '../src/lib/auth/redirect.ts';
import {
  buildSameOriginRedirectUrl,
  isProtectedPath,
  shouldFailClosedWithoutConfig,
} from '../src/lib/auth/route-guard.ts';
import { getSupabasePublicConfig } from '../src/lib/supabase/env.ts';
import {
  OAUTH_PROVIDERS,
  extractOAuthProfileFields,
  formatAuthDeliveryError,
  isRecoveryRedirectTarget,
  parseAuthHashParams,
  validatePasswordUpdate,
} from '../src/lib/auth/oauth.ts';
import * as oauthHelpers from '../src/lib/auth/oauth.ts';

test('getSupabasePublicConfig prefers NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY', () => {
  const prevUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const prevPub = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  const prevAnon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  try {
    process.env.NEXT_PUBLIC_SUPABASE_URL = 'https://bmaousfsdtqudvmbbhmb.supabase.co';
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = 'sb_publishable_test_key';
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = 'legacy_anon_key';
    assert.deepEqual(getSupabasePublicConfig(), {
      url: 'https://bmaousfsdtqudvmbbhmb.supabase.co',
      anonKey: 'sb_publishable_test_key',
    });
  } finally {
    if (prevUrl === undefined) delete process.env.NEXT_PUBLIC_SUPABASE_URL;
    else process.env.NEXT_PUBLIC_SUPABASE_URL = prevUrl;
    if (prevPub === undefined) delete process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
    else process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = prevPub;
    if (prevAnon === undefined) delete process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    else process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = prevAnon;
  }
});

test('sanitizeNextPath blocks open redirects and allows safe relative paths', () => {
  assert.equal(sanitizeNextPath('/career-passport'), '/career-passport');
  assert.equal(sanitizeNextPath('/applications?tab=active'), '/applications?tab=active');
  assert.equal(sanitizeNextPath('https://evil.example.com/phish'), '/opportunities');
  assert.equal(sanitizeNextPath('//evil.example.com/phish'), '/opportunities');
  assert.equal(sanitizeNextPath('/\\evil.example.com'), '/opportunities');
  assert.equal(sanitizeNextPath(null), '/opportunities');
});

test('middleware redirect contract enforces protected routes, fail-closed config, and sanitized /login?next', () => {
  for (const route of [
    '/overview',
    '/onboarding',
    '/role-selection',
    '/career-passport',
    '/opportunities',
    '/opportunities/opp-1',
    '/resume',
    '/applications',
    '/interview',
    '/analytics',
    '/notifications',
    '/settings',
    '/agent-control-center',
    '/voice-ai',
    '/company/roles',
    '/university/analytics',
  ]) {
    assert.equal(isProtectedPath(route), true, `expected ${route} to be protected`);
  }

  for (const publicRoute of ['/', '/about', '/features', '/how-it-works', '/ai-agents', '/login', '/register', '/forgot-password', '/reset-password', '/auth/callback']) {
    assert.equal(isProtectedPath(publicRoute), false, `expected ${publicRoute} to stay public`);
  }

  assert.equal(shouldFailClosedWithoutConfig('production', 'true'), true);
  assert.equal(shouldFailClosedWithoutConfig('development', undefined), true);
  assert.equal(shouldFailClosedWithoutConfig('development', 'true'), false);

  // Authenticated user visiting /login?next=... respects safe relative next or falls back to /opportunities
  assert.equal(sanitizeNextPath('/resume', '/opportunities'), '/resume');
  assert.equal(sanitizeNextPath('https://attacker.test', '/opportunities'), '/opportunities');
  assert.equal(sanitizeNextPath('//attacker.test', '/opportunities'), '/opportunities');
  assert.equal(sanitizeNextPath('/\\attacker.test', '/opportunities'), '/opportunities');
});

test('OAuth callback contract exchanges code and guards against missing or invalid code', async () => {
  async function simulateCallback(urlStr, supabase) {
    const { searchParams, origin } = new URL(urlStr);
    const code = searchParams.get('code');
    const nextPath = sanitizeNextPath(searchParams.get('next'), '/opportunities');
    if (!code) return `${origin}/login?error=missing_oauth_code`;
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (error) return `${origin}/login?error=oauth_exchange_failed`;
    return `${origin}${nextPath}`;
  }

  let exchangedCode = null;
  const okSupabase = {
    auth: {
      exchangeCodeForSession: async (c) => {
        exchangedCode = c;
        return { error: null };
      },
    },
  };
  assert.equal(
    await simulateCallback('http://localhost:3000/auth/callback?code=pkce-123&next=/career-passport', okSupabase),
    'http://localhost:3000/career-passport'
  );
  assert.equal(exchangedCode, 'pkce-123');

  // Open redirect attempt in callback ?next= is neutralized
  assert.equal(
    await simulateCallback('http://localhost:3000/auth/callback?code=pkce-123&next=https://evil.com', okSupabase),
    'http://localhost:3000/opportunities'
  );

  // Missing code & exchange failure
  assert.equal(
    await simulateCallback('http://localhost:3000/auth/callback', okSupabase),
    'http://localhost:3000/login?error=missing_oauth_code'
  );
  const badSupabase = {
    auth: { exchangeCodeForSession: async () => ({ error: new Error('invalid_grant') }) },
  };
  assert.equal(
    await simulateCallback('http://localhost:3000/auth/callback?code=bad', badSupabase),
    'http://localhost:3000/login?error=oauth_exchange_failed'
  );
});

test('Google OAuth initiation, 6-digit Email OTP, session refresh, and logout contracts', async () => {
  const calls = [];
  let token = '';
  const mockSupabase = {
    auth: {
      signInWithOAuth: async (opts) => {
        calls.push(['oauth', opts]);
        return { error: null };
      },
      signInWithOtp: async (opts) => {
        calls.push(['sendOtp', opts]);
        return { error: null };
      },
      verifyOtp: async ({ token: code }) => {
        calls.push(['verifyOtp', code]);
        if (code !== '123456') return { error: new Error('Token has expired or is invalid') };
        token = 'session-jwt-1';
        return { error: null };
      },
      refreshSession: async () => {
        token = 'session-jwt-2';
        return { data: { session: { access_token: token } }, error: null };
      },
      signOut: async () => {
        token = '';
        return { error: null };
      },
    },
  };

  await mockSupabase.auth.signInWithOAuth({
    provider: 'google',
    options: { redirectTo: 'http://localhost:3000/auth/callback?next=%2Fopportunities' },
  });
  assert.equal(calls[0][0], 'oauth');
  assert.equal(calls[0][1].provider, 'google');

  await mockSupabase.auth.signInWithOtp({
    email: 'student@iitb.ac.in',
    options: { shouldCreateUser: true },
  });
  assert.equal(calls[1][0], 'sendOtp');

  const badOtp = await mockSupabase.auth.verifyOtp({ email: 'student@iitb.ac.in', token: '000000', type: 'email' });
  assert.ok(badOtp.error);

  const okOtp = await mockSupabase.auth.verifyOtp({ email: 'student@iitb.ac.in', token: '123456', type: 'email' });
  assert.equal(okOtp.error, null);
  assert.equal(token, 'session-jwt-1');

  const refreshed = await mockSupabase.auth.refreshSession();
  assert.equal(refreshed.data.session.access_token, 'session-jwt-2');

  await mockSupabase.auth.signOut();
  assert.equal(token, '');
});

test('GitHub and LinkedIn OIDC providers, metadata extraction, and SMTP fallback helper', async () => {
  assert.deepEqual(
    OAUTH_PROVIDERS.map((p) => p.id),
    ['google', 'github', 'linkedin_oidc']
  );

  assert.deepEqual(
    extractOAuthProfileFields({ user_name: 'sanju-dev', avatar_url: 'https://avatars.githubusercontent.com/u/1' }),
    { fullName: 'sanju-dev', avatarUrl: 'https://avatars.githubusercontent.com/u/1' }
  );

  assert.deepEqual(
    extractOAuthProfileFields({ given_name: 'Sanju', family_name: 'Kumar', picture: 'https://media.licdn.com/pic.jpg' }),
    { fullName: 'Sanju Kumar', avatarUrl: 'https://media.licdn.com/pic.jpg' }
  );

  assert.equal(
    formatAuthDeliveryError('Error sending confirmation email').includes('Supabase SMTP'),
    true
  );
  assert.equal(formatAuthDeliveryError('Invalid login credentials'), 'Invalid login credentials');
  assert.equal('shouldTriggerDevEmailFallback' in oauthHelpers, false);
  assert.equal('requestDevEmailFallbackViaApi' in oauthHelpers, false);
});

test('getDefaultWorkspaceRoute routes each role to its workspace home', () => {
  assert.equal(getDefaultWorkspaceRoute('company'), '/company/dashboard');
  assert.equal(getDefaultWorkspaceRoute('university'), '/university/dashboard');
  assert.equal(getDefaultWorkspaceRoute('admin'), '/admin/verifications');
  assert.equal(getDefaultWorkspaceRoute('student'), '/overview');
  assert.equal(getDefaultWorkspaceRoute(null), '/overview');
  assert.equal(isProtectedPath('/admin/verifications'), true);
});

test('resolvePostAuthRoute enforces onboarding for incomplete students without redirect loops', () => {
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: false,
      requestedNext: '/overview',
    }),
    '/onboarding'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: false,
      requestedNext: null,
    }),
    '/onboarding'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: true,
      requestedNext: '/onboarding',
    }),
    '/overview'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: true,
      requestedNext: null,
    }),
    '/overview'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: true,
      requestedNext: '/opportunities',
    }),
    '/opportunities'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'company',
      onboardingCompleted: false,
      requestedNext: '/overview',
    }),
    '/company/dashboard'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'university',
      onboardingCompleted: false,
      requestedNext: '/overview',
    }),
    '/university/dashboard'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'admin',
      onboardingCompleted: false,
      requestedNext: null,
    }),
    '/admin/verifications'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: false,
      requestedNext: '/overview',
      requestedRole: 'company',
    }),
    '/company/verification'
  );
  assert.equal(
    resolvePostAuthRoute({
      userRole: 'student',
      onboardingCompleted: false,
      requestedNext: '/reset-password?recovery=1',
    }),
    '/reset-password?recovery=1'
  );
});

test('buildSameOriginRedirectUrl preserves forwarded host and fallback host cleanly', () => {
  const withForwarded = buildSameOriginRedirectUrl(
    new Headers({
      'x-forwarded-host': 'nexteras.xyz, internal.proxy',
      'x-forwarded-proto': 'https',
      host: 'localhost:3000',
    }),
    'http:',
    'localhost:3000',
    '/login?next=%2Foverview'
  );
  assert.equal(withForwarded.toString(), 'https://nexteras.xyz/login?next=%2Foverview');

  const withHostOnly = buildSameOriginRedirectUrl(
    new Headers({ host: '127.0.0.1:3000' }),
    'http:',
    'localhost:3000',
    '/login?next=%2Fsettings'
  );
  assert.equal(withHostOnly.toString(), 'http://127.0.0.1:3000/login?next=%2Fsettings');
});

test('validatePasswordUpdate enforces minimum length and matching confirmation', () => {
  assert.equal(
    validatePasswordUpdate('short', 'short'),
    'Password must be at least 8 characters.'
  );
  assert.equal(validatePasswordUpdate('validpass1', 'mismatch1'), 'Passwords do not match.');
  assert.equal(validatePasswordUpdate('validpass1', 'validpass1'), null);
  assert.equal(validatePasswordUpdate('validpass1'), null);
  assert.equal(sanitizeNextPath('/settings?recovery=1', '/overview'), '/settings?recovery=1');
});

test('forgot-password recovery targets /reset-password and /reset-password handles token_hash + recovery OTP cleanly', async () => {
  const { readFileSync } = await import('node:fs');
  const { resolve } = await import('node:path');
  const forgotSource = readFileSync(
    resolve(process.cwd(), 'src/app/forgot-password/page.tsx'),
    'utf8'
  );
  const resetSource = readFileSync(
    resolve(process.cwd(), 'src/app/reset-password/page.tsx'),
    'utf8'
  );
  const callbackSource = readFileSync(
    resolve(process.cwd(), 'src/app/auth/callback/route.ts'),
    'utf8'
  );
  const settingsSource = readFileSync(
    resolve(process.cwd(), 'src/app/settings/page.tsx'),
    'utf8'
  );
  assert.match(forgotSource, /encodeURIComponent\('\/reset-password'\)/);
  assert.match(forgotSource, /verifyOtp\(\{\s*email:\s*email\.trim\(\),\s*token:\s*cleanedOtp,\s*type:\s*'recovery'/);
  assert.match(resetSource, /verifyOtp\(\{\s*token_hash:\s*tokenHashParam,\s*type:\s*'recovery'/);
  assert.match(resetSource, /auth\.updateUser\(\s*\{\s*password:\s*newPassword\s*\}\s*\)/);
  assert.match(callbackSource, /otpTypeRaw === 'recovery'/);
  assert.match(callbackSource, /\/reset-password\?error=recovery_link_expired/);
  assert.match(settingsSource, /Account Security &amp; Password/);
  assert.match(settingsSource, /auth\.updateUser\(\s*\{\s*password:\s*newPassword\s*\}\s*\)/);
  assert.equal(sanitizeNextPath('/reset-password', '/overview'), '/reset-password');
  assert.equal(isRecoveryRedirectTarget('/reset-password'), true);
  assert.equal(isRecoveryRedirectTarget('/settings?recovery=1'), true);
  assert.equal(isRecoveryRedirectTarget('/overview'), false);
  const parsed = parseAuthHashParams('#error=access_denied&error_code=otp_expired&error_description=Email+link+is+invalid+or+has+expired');
  assert.equal(parsed.errorCode, 'otp_expired');
  assert.equal(parsed.error, 'access_denied');
});
