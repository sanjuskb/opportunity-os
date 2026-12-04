export const PROTECTED_PREFIXES = [
  '/overview',
  '/onboarding',
  '/role-selection',
  '/career-passport',
  '/opportunities',
  '/resume',
  '/applications',
  '/interview',
  '/analytics',
  '/notifications',
  '/settings',
  '/agent-control-center',
  '/voice-ai',
  '/company',
  '/university',
  '/admin',
] as const;

export function isProtectedPath(pathname: string): boolean {
  return PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

export function shouldFailClosedWithoutConfig(
  nodeEnv: string | undefined = process.env.NODE_ENV,
  allowDevBypass: string | undefined = process.env.NEXT_PUBLIC_ALLOW_DEV_BYPASS
): boolean {
  if (nodeEnv === 'production') {
    return true;
  }
  return allowDevBypass !== 'true';
}

export interface HeaderGetter {
  get(name: string): string | null;
}

/**
 * Resolve redirect target URL against the request's forwarded/Host origin
 * so custom domains and reverse proxies preserve same-origin redirects.
 */
export function buildSameOriginRedirectUrl(
  headers: HeaderGetter,
  fallbackProtocol: string,
  fallbackHost: string,
  pathnameAndSearch: string
): URL {
  const forwardedHost = headers.get('x-forwarded-host')?.split(',')[0]?.trim();
  const hostHeader = headers.get('host')?.split(',')[0]?.trim();
  const protoHeader = headers.get('x-forwarded-proto')?.split(',')[0]?.trim();
  const normalizedProto = fallbackProtocol.endsWith(':')
    ? fallbackProtocol
    : `${fallbackProtocol}:`;
  const protocol = protoHeader ? `${protoHeader}:` : normalizedProto;
  const host = forwardedHost || hostHeader || fallbackHost;
  return new URL(pathnameAndSearch, `${protocol}//${host}`);
}
