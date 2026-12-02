import type { Metadata } from 'next';
import { AuthProvider } from '@/components/auth/AuthProvider';
import { PostHogProvider } from '@/components/providers/PostHogProvider';
import { QueryProvider } from '@/components/providers/QueryProvider';
import './globals.css';

export const metadata: Metadata = {
  title: 'NexteRaS — The Upcoming Era. | AI Career Intelligence System',
  description: 'An AI-powered career intelligence and autonomous employability system across 9 Indian regional languages.',
  openGraph: {
    title: 'NexteRaS — The Upcoming Era.',
    description: 'An AI-powered career intelligence and autonomous employability system.',
    siteName: 'NexteRaS',
    type: 'website',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <head>
        <meta name="darkreader-lock" />
      </head>
      <body className="antialiased selection:bg-indigo-500 selection:text-white" suppressHydrationWarning>
        <QueryProvider>
          <AuthProvider>
            <PostHogProvider>{children}</PostHogProvider>
          </AuthProvider>
        </QueryProvider>
      </body>
    </html>
  );
}
