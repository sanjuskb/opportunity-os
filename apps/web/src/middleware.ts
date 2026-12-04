import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';
import { resolvePostAuthRoute, sanitizeNextPath } from '@/lib/auth/redirect';
import {
  buildSameOriginRedirectUrl,
  isProtectedPath,
  shouldFailClosedWithoutConfig,
} from '@/lib/auth/route-guard';
import { getSupabasePublicConfig } from '@/lib/supabase/env';

function buildSameOriginUrl(request: NextRequest, pathnameAndSearch: string): URL {
  return buildSameOriginRedirectUrl(
    request.headers,
    request.nextUrl.protocol,
    request.nextUrl.host,
    pathnameAndSearch
  );
}

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const protectedRoute = isProtectedPath(pathname);
  const config = getSupabasePublicConfig();

  if (!config) {
    if (protectedRoute && shouldFailClosedWithoutConfig()) {
      const nextTarget = encodeURIComponent(`${pathname}${search}`);
      return NextResponse.redirect(
        buildSameOriginUrl(request, `/login?error=auth_unconfigured&next=${nextTarget}`)
      );
    }
    return NextResponse.next({ request });
  }

  let response = NextResponse.next({ request });

  const supabase = createServerClient(config.url, config.anonKey, {
    cookies: {
      getAll() {
        return request.cookies.getAll();
      },
      setAll(cookiesToSet) {
        cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        cookiesToSet.forEach(({ name, value, options }) =>
          response.cookies.set(name, value, options)
        );
      },
    },
  });

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user && protectedRoute) {
    const nextTarget = encodeURIComponent(`${pathname}${search}`);
    return NextResponse.redirect(buildSameOriginUrl(request, `/login?next=${nextTarget}`));
  }

  if (
    user &&
    (pathname === '/login' ||
      pathname === '/register' ||
      pathname === '/overview' ||
      pathname === '/onboarding')
  ) {
    let userRole: string | null = null;
    let onboardingCompleted: boolean | null = null;
    try {
      const { data: profileRow, error: profileError } = await supabase
        .from('profiles')
        .select('user_role, onboarding_completed')
        .eq('id', user.id)
        .maybeSingle();
      if (!profileError && profileRow) {
        userRole = (profileRow.user_role as string | null) ?? 'student';
        onboardingCompleted =
          typeof profileRow.onboarding_completed === 'boolean'
            ? profileRow.onboarding_completed
            : null;
      }
    } catch {
      // Fall back to client-side profile guard if PostgREST is unreachable
    }

    if (pathname === '/login' || pathname === '/register') {
      const requestedNext = request.nextUrl.searchParams.get('next');
      const requestedRole =
        typeof user.user_metadata?.requested_role === 'string'
          ? user.user_metadata.requested_role
          : null;
      const dest =
        userRole !== null
          ? resolvePostAuthRoute({
              userRole,
              onboardingCompleted,
              requestedNext,
              requestedRole,
            })
          : sanitizeNextPath(requestedNext, '/overview');
      return NextResponse.redirect(buildSameOriginUrl(request, dest));
    }

    if (
      pathname === '/overview' &&
      (userRole ?? 'student') === 'student' &&
      onboardingCompleted === false
    ) {
      return NextResponse.redirect(buildSameOriginUrl(request, '/onboarding'));
    }
  }

  return response;
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)',
  ],
};
