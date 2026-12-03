'use client';

import React, { useState } from 'react';
import type { OAuthProviderId } from '@opportunity-os/shared-types';
import { createClient } from '@/lib/supabase/client';
import { OAUTH_PROVIDERS } from '@/lib/auth/oauth';

interface OAuthButtonsProps {
  nextPath: string;
  mode?: 'signin' | 'signup';
  disabled?: boolean;
  isConfigured: boolean;
  onStart?: () => void;
  onError: (message: string | null) => void;
}

function ProviderIcon({ provider }: { provider: OAuthProviderId }) {
  if (provider === 'google') {
    return (
      <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="#4285F4"
          d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
        />
        <path
          fill="#34A853"
          d="M12 24c3.3 0 6.08-1.09 8.1-2.96l-3.88-3.05c-1.1.74-2.51 1.18-4.22 1.18-3.24 0-5.99-2.19-6.97-5.13H1.02v3.14C3.03 21.18 7.19 24 12 24Z"
        />
        <path
          fill="#FBBC05"
          d="M5.03 14.04A7.2 7.2 0 0 1 4.65 12c0-.71.13-1.4.38-2.04V6.82H1.02A11.98 11.98 0 0 0 0 12c0 1.94.46 3.77 1.02 5.18l4.01-3.14Z"
        />
        <path
          fill="#EA4335"
          d="M12 4.83c1.8 0 3.41.62 4.68 1.84l3.51-3.51C18.07 1.19 15.3 0 12 0 7.19 0 3.03 2.82 1.02 6.82l4.01 3.14C6.01 7.02 8.76 4.83 12 4.83Z"
        />
      </svg>
    );
  }
  if (provider === 'github') {
    return (
      <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path
          fillRule="evenodd"
          clipRule="evenodd"
          d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12Z"
        />
      </svg>
    );
  }
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" fill="#0A66C2" aria-hidden="true">
      <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286ZM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065Zm1.782 13.019H3.555V9h3.564v11.452ZM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003Z" />
    </svg>
  );
}

export function OAuthButtons({
  nextPath,
  mode = 'signin',
  disabled = false,
  isConfigured,
  onStart,
  onError,
}: OAuthButtonsProps) {
  const [loadingProvider, setLoadingProvider] = useState<OAuthProviderId | null>(null);

  async function handleProviderLogin(provider: OAuthProviderId, label: string) {
    if (!isConfigured) {
      onError('Supabase public environment variables are not configured.');
      return;
    }
    onError(null);
    onStart?.();
    setLoadingProvider(provider);
    try {
      const supabase = createClient();
      const redirectTo = nextPath.trim()
        ? `${window.location.origin}/auth/callback?next=${encodeURIComponent(nextPath)}`
        : `${window.location.origin}/auth/callback`;
      const { error } = await supabase.auth.signInWithOAuth({
        provider,
        options: { redirectTo },
      });
      if (error) {
        onError(error.message);
        setLoadingProvider(null);
      }
    } catch (err) {
      onError(err instanceof Error ? err.message : `${label} sign-in failed.`);
      setLoadingProvider(null);
    }
  }

  const google = OAUTH_PROVIDERS[0];
  const secondary = OAUTH_PROVIDERS.slice(1);
  const verb = mode === 'signup' ? 'Sign up' : 'Continue';

  return (
    <div className="space-y-2.5">
      <button
        type="button"
        onClick={() => void handleProviderLogin(google.id, google.label)}
        disabled={disabled || loadingProvider !== null || !isConfigured}
        className="w-full flex items-center justify-center gap-2.5 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 hover:bg-slate-100 disabled:opacity-50 transition"
      >
        <ProviderIcon provider={google.id} />
        <span>
          {loadingProvider === google.id ? `Redirecting to ${google.label}...` : `${verb} with ${google.label}`}
        </span>
      </button>

      <div className="grid grid-cols-2 gap-2.5">
        {secondary.map((spec) => (
          <button
            key={spec.id}
            type="button"
            onClick={() => void handleProviderLogin(spec.id, spec.label)}
            disabled={disabled || loadingProvider !== null || !isConfigured}
            className="flex items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800 hover:border-slate-600 disabled:opacity-50 transition"
          >
            <ProviderIcon provider={spec.id} />
            <span>
              {loadingProvider === spec.id ? 'Connecting...' : `${verb} with ${spec.label}`}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
