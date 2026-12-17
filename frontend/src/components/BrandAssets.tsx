import React from 'react';

export const CivicFlowLogo: React.FC<{ className?: string }> = ({ className = 'w-8 h-8' }) => (
  <svg
    viewBox="0 0 40 40"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    aria-hidden="true"
  >
    <rect width="40" height="40" rx="10" fill="#0F2747" />
    {/* Civic pillar / skyline base */}
    <path d="M9 29V18H13V29H9ZM15 29V14H19V29H15ZM21 29V20H25V29H21Z" fill="#38BDF8" fillOpacity="0.85" />
    {/* Intelligent routing arc */}
    <path
      d="M11 15C15 9 23 9 28 14"
      stroke="#14B8A6"
      strokeWidth="2.4"
      strokeLinecap="round"
    />
    {/* Verified resolution node */}
    <circle cx="29.5" cy="14.5" r="4.5" fill="#0D9488" />
    <path
      d="M27.6 14.5L29 15.9L31.6 13.2"
      stroke="#FFFFFF"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

export const CitySkylineIllustration: React.FC<{ className?: string }> = ({ className = '' }) => (
  <svg
    viewBox="0 0 560 280"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    role="img"
    aria-label="Illustration of civic skyline and smart grievance routing pathways"
  >
    <defs>
      <linearGradient id="skyGlow" x1="0" y1="0" x2="560" y2="280" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#2563EB" stopOpacity="0.14" />
        <stop offset="100%" stopColor="#0D9488" stopOpacity="0.16" />
      </linearGradient>
    </defs>
    <rect x="16" y="20" width="528" height="240" rx="20" fill="url(#skyGlow)" />

    {/* Routing signal arcs */}
    <path
      d="M110 112 C 190 52, 340 48, 438 98"
      stroke="#2563EB"
      strokeWidth="2"
      strokeDasharray="5 5"
      strokeOpacity="0.55"
    />
    <path
      d="M145 148 C 230 92, 345 94, 438 130"
      stroke="#0D9488"
      strokeWidth="2"
      strokeOpacity="0.65"
    />

    {/* Civic buildings */}
    <rect x="58" y="138" width="44" height="96" rx="4" fill="#0F2747" fillOpacity="0.85" />
    <rect x="112" y="106" width="56" height="128" rx="4" fill="#1E3A5F" />
    <rect x="178" y="124" width="48" height="110" rx="4" fill="#0F2747" fillOpacity="0.9" />
    <rect x="236" y="84" width="66" height="150" rx="5" fill="#0F2747" />
    <rect x="314" y="114" width="52" height="120" rx="4" fill="#1E3A5F" />
    <rect x="376" y="132" width="46" height="102" rx="4" fill="#0F2747" fillOpacity="0.85" />
    <rect x="432" y="102" width="64" height="132" rx="5" fill="#0D9488" fillOpacity="0.88" />

    {/* Building windows */}
    <g fill="#93C5FD" fillOpacity="0.45">
      <rect x="124" y="120" width="10" height="12" rx="1.5" />
      <rect x="142" y="120" width="10" height="12" rx="1.5" />
      <rect x="124" y="142" width="10" height="12" rx="1.5" />
      <rect x="142" y="142" width="10" height="12" rx="1.5" />
      <rect x="250" y="102" width="12" height="14" rx="2" />
      <rect x="272" y="102" width="12" height="14" rx="2" />
      <rect x="250" y="126" width="12" height="14" rx="2" />
      <rect x="272" y="126" width="12" height="14" rx="2" />
      <rect x="250" y="150" width="12" height="14" rx="2" />
      <rect x="272" y="150" width="12" height="14" rx="2" />
    </g>

    {/* Verified route nodes */}
    <circle cx="110" cy="112" r="7" fill="#2563EB" />
    <circle cx="269" cy="70" r="8" fill="#0D9488" />
    <circle cx="438" cy="98" r="11" fill="#16A34A" />
    <path
      d="M433.5 98L436.7 101.2L443 94.8"
      stroke="#FFFFFF"
      strokeWidth="2.2"
      strokeLinecap="round"
      strokeLinejoin="round"
    />

    {/* Street baseline */}
    <rect x="36" y="234" width="488" height="6" rx="3" fill="#0F2747" fillOpacity="0.3" />
  </svg>
);
