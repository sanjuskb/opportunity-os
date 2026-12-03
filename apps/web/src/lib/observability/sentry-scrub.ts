const SENSITIVE_HEADER_KEYS = new Set([
  'authorization',
  'cookie',
  'set-cookie',
  'x-api-key',
  'apikey',
  'x-olostep-secret',
  'x-supabase-auth',
  'x-forwarded-for',
  'x-real-ip',
  'forwarded',
]);

const SENSITIVE_KEY_MARKERS = [
  'password',
  'passwd',
  'secret',
  'access_token',
  'refresh_token',
  'id_token',
  'api_key',
  'apikey',
  'authorization',
  'cookie',
  'otp',
  'handoff',
  'service_role',
  'jwt',
  'private_key',
  'raw_text',
  'rawtext',
  'master_content',
  'mastercontent',
  'tailored_content',
  'tailoredcontent',
  'resume_text',
  'resumetext',
  'transcript',
  'answer_text',
  'answertext',
  'applicant_notes',
  'applicantnotes',
  'questionnaire_answers',
  'questionnaireanswers',
  'email',
  'phone',
  'full_name',
  'fullname',
];

const SENSITIVE_QUERY_KEYS = new Set([
  'token',
  'access_token',
  'refresh_token',
  'token_hash',
  'code',
  'ticket',
  'otp',
  'password',
  'secret',
  'key',
  'apikey',
  'api_key',
  'automationtoken',
]);

const SECRET_PATTERNS: RegExp[] = [
  /Bearer\s+[A-Za-z0-9\-._~+/]+=*/gi,
  /\bsntry[a-z]?_[A-Za-z0-9_-]{10,}\b/g,
  /\bph[cx]_[A-Za-z0-9_-]{10,}\b/g,
  /\bAIza[0-9A-Za-z_-]{20,}\b/g,
  /\bre_[0-9A-Za-z_]{16,}\b/g,
  /\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/g,
  /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g,
];

const REDACTED = '[Filtered]';

function isSensitiveKey(key: string): boolean {
  const low = key.trim().toLowerCase();
  if (low === 'token' || low === 'tokens' || low === 'dsn') return true;
  return SENSITIVE_KEY_MARKERS.some((m) => low.includes(m));
}

export function scrubSecretStrings(input: string): string {
  let out = input;
  for (const pat of SECRET_PATTERNS) {
    out = out.replace(pat, REDACTED);
  }
  return out;
}

export function scrubUrlQueryParams(rawUrl: string): string {
  try {
    const parsed = new URL(rawUrl, 'http://localhost');
    let changed = false;
    for (const key of Array.from(parsed.searchParams.keys())) {
      if (SENSITIVE_QUERY_KEYS.has(key.toLowerCase()) || isSensitiveKey(key)) {
        parsed.searchParams.set(key, REDACTED);
        changed = true;
      }
    }
    if (!changed) return scrubSecretStrings(rawUrl);
    if (rawUrl.startsWith('http://') || rawUrl.startsWith('https://')) {
      return scrubSecretStrings(parsed.toString());
    }
    return scrubSecretStrings(`${parsed.pathname}${parsed.search}${parsed.hash}`);
  } catch {
    return scrubSecretStrings(rawUrl);
  }
}

function sanitizeUnknown(val: unknown, keyHint = '', depth = 0): unknown {
  if (keyHint && isSensitiveKey(keyHint)) {
    return REDACTED;
  }
  if (depth > 6) {
    return REDACTED;
  }
  if (typeof val === 'string') {
    return scrubSecretStrings(val);
  }
  if (Array.isArray(val)) {
    return val.slice(0, 50).map((item) => sanitizeUnknown(item, '', depth + 1));
  }
  if (val && typeof val === 'object') {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(val as Record<string, unknown>)) {
      out[k] = sanitizeUnknown(v, k, depth + 1);
    }
    return out;
  }
  return val;
}

export function scrubSentryPayload<T extends object>(event: T): T {
  const mutable = event as unknown as Record<string, unknown>;

  if (mutable.request && typeof mutable.request === 'object') {
    const req = { ...(mutable.request as Record<string, unknown>) };
    delete req.data;
    delete req.cookies;

    if (req.headers && typeof req.headers === 'object') {
      const nextHeaders: Record<string, string> = {};
      for (const [k, v] of Object.entries(req.headers as Record<string, unknown>)) {
        nextHeaders[k] = SENSITIVE_HEADER_KEYS.has(k.toLowerCase())
          ? REDACTED
          : scrubSecretStrings(String(v ?? ''));
      }
      req.headers = nextHeaders;
    }

    if (typeof req.url === 'string') {
      req.url = scrubUrlQueryParams(req.url);
    }

    if (typeof req.query_string === 'string' && req.query_string) {
      const params = new URLSearchParams(req.query_string);
      for (const key of Array.from(params.keys())) {
        if (SENSITIVE_QUERY_KEYS.has(key.toLowerCase()) || isSensitiveKey(key)) {
          params.set(key, REDACTED);
        }
      }
      req.query_string = scrubSecretStrings(params.toString());
    }

    mutable.request = req;
  }

  if (mutable.user && typeof mutable.user === 'object') {
    const rawUser = mutable.user as Record<string, unknown>;
    if (rawUser.id) {
      mutable.user = { id: rawUser.id };
    } else {
      delete mutable.user;
    }
  }

  for (const key of ['extra', 'contexts', 'tags'] as const) {
    if (mutable[key] && typeof mutable[key] === 'object') {
      mutable[key] = sanitizeUnknown(mutable[key]);
    }
  }

  if (Array.isArray(mutable.breadcrumbs)) {
    mutable.breadcrumbs = mutable.breadcrumbs.slice(0, 50).map((b) => sanitizeUnknown(b));
  }

  if (mutable.exception && typeof mutable.exception === 'object') {
    const excObj = mutable.exception as Record<string, unknown>;
    if (Array.isArray(excObj.values)) {
      for (const item of excObj.values) {
        if (!item || typeof item !== 'object') continue;
        const excVal = item as Record<string, unknown>;
        if (typeof excVal.value === 'string') {
          excVal.value = scrubSecretStrings(excVal.value);
        }
        if (excVal.stacktrace && typeof excVal.stacktrace === 'object') {
          const st = excVal.stacktrace as Record<string, unknown>;
          if (Array.isArray(st.frames)) {
            for (const frame of st.frames) {
              if (frame && typeof frame === 'object') {
                delete (frame as Record<string, unknown>).vars;
              }
            }
          }
        }
      }
    }
  }

  return event;
}

export function getSharedSentryOptions() {
  const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN?.trim() || '';
  const environment =
    process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT?.trim() ||
    process.env.NEXT_PUBLIC_VERCEL_ENV?.trim() ||
    process.env.VERCEL_ENV?.trim() ||
    process.env.NODE_ENV ||
    'development';
  const commitSha =
    process.env.NEXT_PUBLIC_VERCEL_GIT_COMMIT_SHA?.trim() ||
    process.env.VERCEL_GIT_COMMIT_SHA?.trim() ||
    '';
  const release =
    process.env.NEXT_PUBLIC_APP_RELEASE?.trim() ||
    (commitSha ? `nexteras-web@${commitSha.slice(0, 12)}` : 'nexteras-web@0.1.0');
  const isProd = environment.toLowerCase() === 'production';

  return {
    dsn,
    enabled: Boolean(dsn),
    environment,
    release,
    sendDefaultPii: false,
    tracesSampleRate: isProd ? 0.1 : 0.0,
    beforeSend<T extends object>(event: T): T | null {
      return scrubSentryPayload(event);
    },
    beforeSendSpan<T extends object>(span: T): T {
      return scrubSentryPayload(span) ?? span;
    },
  };
}

const POSTHOG_SENSITIVE_PROP_KEYS = new Set([
  'email',
  'phone',
  'fullname',
  'full_name',
  'password',
  'otp',
  'access_token',
  'refresh_token',
  'id_token',
  'session_token',
  'secret',
  'apikey',
  'api_key',
  'resume',
  'rawtext',
  'raw_text',
  'mastercontent',
  'master_content',
  'tailoredcontent',
  'tailored_content',
  'transcript',
  'answertext',
  'answer_text',
  'applicantnotes',
  'applicant_notes',
  'questionnaireanswers',
  'questionnaire_answers',
  'cgpa',
]);

export function sanitizePostHogProperties(
  props: Record<string, unknown>,
  depth = 0
): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, val] of Object.entries(props)) {
    const low = key.trim().toLowerCase();
    // Preserve PostHog's required write-only project token (`phc_*`) while blocking user/auth tokens.
    if (low === 'token') {
      if (typeof val === 'string' && val.startsWith('phc_')) {
        out[key] = val;
      }
      continue;
    }
    if (POSTHOG_SENSITIVE_PROP_KEYS.has(low) || low.includes('password') || low.includes('secret')) {
      continue;
    }
    if (
      key === '$current_url' ||
      key === '$referrer' ||
      key === '$referring_domain' ||
      key.endsWith('_url') ||
      key.endsWith('_referrer')
    ) {
      if (typeof val === 'string') {
        out[key] = scrubUrlQueryParams(val);
      }
      continue;
    }
    if (key === '$ip') {
      continue;
    }
    if (typeof val === 'string') {
      out[key] = scrubSecretStrings(val).slice(0, 300);
    } else if (typeof val === 'number' || typeof val === 'boolean' || val === null) {
      out[key] = val;
    } else if (Array.isArray(val) && depth < 2) {
      out[key] = val
        .slice(0, 20)
        .filter((item) => typeof item === 'string' || typeof item === 'number' || typeof item === 'boolean')
        .map((item) => (typeof item === 'string' ? scrubSecretStrings(item).slice(0, 120) : item));
    } else if (typeof val === 'object' && val !== null && !Array.isArray(val) && depth < 2) {
      out[key] = sanitizePostHogProperties(val as Record<string, unknown>, depth + 1);
    }
  }
  return out;
}
