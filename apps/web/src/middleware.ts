import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';
import { sanitizeNextPath } from '@/lib/auth/redirect';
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

  if (user && (pathname === '/login' || pathname === '/register')) {
    const safeNext = sanitizeNextPath(request.nextUrl.searchParams.get('next'), '/overview');
    return NextResponse.redirect(buildSameOriginUrl(request, safeNext));
  }

  return response;
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)',
  ],
};
