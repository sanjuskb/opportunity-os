'use client';

import React, { useEffect } from 'react';
import * as Sentry from '@sentry/nextjs';

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    Sentry.captureException(error);
  }, [error]);

  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#090D16] text-white flex items-center justify-center px-4 antialiased">
        <div className="max-w-md w-full rounded-2xl border border-rose-500/30 bg-[#0D1322] p-6 space-y-4 text-center shadow-2xl">
          <h1 className="text-lg font-bold text-white">Application Error</h1>
          <p className="text-xs text-slate-400">
            NexteRaS encountered an unexpected error. Please retry or reload the workspace.
          </p>
          <button
            type="button"
            onClick={() => reset()}
            className="inline-flex items-center justify-center rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500 transition"
          >
            Reload View
          </button>
        </div>
      </body>
    </html>
  );
}
