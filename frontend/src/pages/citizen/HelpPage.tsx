import React from 'react';
import { Card } from '../../components/ui/Primitives';

export const HelpPage: React.FC = () => {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Help, Privacy & About CivicFlow</h1>
        <p className="text-sm text-[var(--cf-text-muted)]">
          Guidance for citizens and academic project documentation summary.
        </p>
      </div>

      <Card className="p-6 space-y-3">
        <h2 className="text-base font-semibold">About This Academic Project</h2>
        <p className="text-sm text-[var(--cf-text-muted)] leading-relaxed">
          <strong>CivicFlow</strong> is the upgraded v2 implementation of the{' '}
          <strong>Public Grievance Auto-Routing System</strong> (Team 11: Sohail Shaikh, Tejas Koli, Shadab Shaikh;
          School of Computing, B.Tech CSE AI &amp; ML, 2026–2027). It demonstrates supervised multi-class civic
          complaint routing across seven departments (Roads, Water Supply, Electricity, Sanitation, Drainage, Public
          Health, Others), confidence-based human review fallback, semantic duplicate checks, and idempotent SLA-driven
          escalation.
        </p>
        <p className="text-xs text-[var(--cf-text-muted)]">
          Disclaimer: CivicFlow is a standalone academic demonstrator and is not integrated with CPGRAMS or any live municipal authority.
        </p>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold">Frequently Asked Questions</h2>
        <div className="space-y-3 text-sm">
          <div>
            <h3 className="font-semibold">How does automatic routing work?</h3>
            <p className="text-[var(--cf-text-muted)] text-xs mt-0.5">
              Your description is analyzed by a calibrated text classifier. When confidence meets the validated threshold, it routes directly to the department; otherwise an intake officer verifies the department manually.
            </p>
          </div>
          <div>
            <h3 className="font-semibold">How is my privacy protected?</h3>
            <p className="text-[var(--cf-text-muted)] text-xs mt-0.5">
              Phone numbers, email addresses, Aadhaar-like 12-digit numbers, and PAN-like IDs are automatically masked before storage and model inference. Uploaded images have EXIF metadata stripped.
            </p>
          </div>
          <div>
            <h3 className="font-semibold">Is this an emergency dispatch service?</h3>
            <p className="text-[var(--cf-text-muted)] text-xs mt-0.5">
              No. For immediate life-threatening, fire, or medical emergencies, always dial local emergency services (112).
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
};
