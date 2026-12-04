'use client';

import React from 'react';
import type { CompanyVerificationStatus } from '@opportunity-os/shared-types';
import { Badge, type BadgeProps } from '@/components/ui/Badge';

const STATUS_META: Record<
  CompanyVerificationStatus,
  { label: string; variant: BadgeProps['variant']; summary: string }
> = {
  NOT_SUBMITTED: {
    label: 'Not Submitted',
    variant: 'slate',
    summary:
      'Complete your legal entity identifiers (MCA21 CIN / GSTIN / Udyam / official website) and submit for verification before publishing internships.',
  },
  PENDING_REVIEW: {
    label: 'Pending Verification',
    variant: 'amber',
    summary:
      'Your verification dossier has been submitted and is queued for administrative review. Internship publishing remains locked until status becomes VERIFIED.',
  },
  UNDER_REVIEW: {
    label: 'Under Review',
    variant: 'sapphire',
    summary:
      'An authorized NexteRaS verifier is currently inspecting your corporate records and supporting documents.',
  },
  VERIFIED: {
    label: 'Verified Entity',
    variant: 'emerald',
    summary:
      'Corporate identity verified. Your organization is authorized to publish internships and view pre-screened candidate profiles.',
  },
  NEEDS_MORE_INFORMATION: {
    label: 'Needs More Info',
    variant: 'violet',
    summary:
      'The reviewer requested additional details or supporting documents. Update your details and resubmit for verification.',
  },
  REJECTED: {
    label: 'Rejected',
    variant: 'danger',
    summary:
      'Verification was rejected based on the reviewer feedback below. Correct the details or upload valid entity documentation to resubmit.',
  },
};

export function getVerificationStatusMeta(status?: CompanyVerificationStatus | null) {
  return STATUS_META[status ?? 'NOT_SUBMITTED'] ?? STATUS_META.NOT_SUBMITTED;
}

export function VerificationStatusBadge({ status }: { status?: CompanyVerificationStatus | null }) {
  const meta = getVerificationStatusMeta(status);
  return <Badge variant={meta.variant}>{meta.label}</Badge>;
}
