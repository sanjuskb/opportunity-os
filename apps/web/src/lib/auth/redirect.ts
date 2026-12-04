export function getDefaultWorkspaceRoute(userRole?: string | null): string {
  const normalized = (userRole ?? '').trim().toLowerCase();
  if (normalized === 'company') return '/company/dashboard';
  if (normalized === 'university') return '/university/dashboard';
  if (normalized === 'admin') return '/admin/verifications';
  return '/overview';
}

export function sanitizeNextPath(
  rawNext: string | null | undefined,
  fallback: string = '/opportunities'
): string {
  if (!rawNext) {
    return fallback;
  }
  const trimmed = rawNext.trim();
  if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.includes('\\')) {
    return fallback;
  }
  try {
    const parsed = new URL(trimmed, 'http://localhost');
    if (parsed.origin !== 'http://localhost') {
      return fallback;
    }
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return fallback;
  }
}

export interface PostAuthRouteInput {
  userRole?: string | null;
  onboardingCompleted?: boolean | null;
  requestedNext?: string | null;
  requestedRole?: string | null;
}

/**
 * Single consistent post-authentication destination resolver across
 * middleware, OAuth/OTP callback, login, and registration flows.
 */
export function resolvePostAuthRoute({
  userRole,
  onboardingCompleted,
  requestedNext,
  requestedRole,
}: PostAuthRouteInput): string {
  const normalizedRole = (userRole ?? '').trim().toLowerCase();
  const normalizedRequestedRole = (requestedRole ?? '').trim().toLowerCase();

  if (
    requestedNext &&
    (requestedNext.trim() === '/reset-password' ||
      requestedNext.trim().startsWith('/reset-password?'))
  ) {
    return sanitizeNextPath(requestedNext, '/reset-password');
  }

  if (normalizedRole === 'company') {
    const safe = sanitizeNextPath(requestedNext, '/company/dashboard');
    return safe.startsWith('/company') || safe === '/settings' ? safe : '/company/dashboard';
  }
  if (normalizedRole === 'university') {
    const safe = sanitizeNextPath(requestedNext, '/university/dashboard');
    return safe.startsWith('/university') || safe === '/settings' ? safe : '/university/dashboard';
  }
  if (normalizedRole === 'admin') {
    const safe = sanitizeNextPath(requestedNext, '/admin/verifications');
    return safe.startsWith('/admin') || safe === '/settings' ? safe : '/admin/verifications';
  }

  if (
    (!normalizedRole || normalizedRole === 'student') &&
    normalizedRequestedRole === 'company'
  ) {
    return '/company/verification';
  }

  if (onboardingCompleted === false) {
    return '/onboarding';
  }

  const safe = sanitizeNextPath(requestedNext, '/overview');
  if (safe === '/onboarding' && onboardingCompleted === true) {
    return '/overview';
  }
  if (safe === '/login' || safe === '/register') {
    return '/overview';
  }
  return safe;
}
