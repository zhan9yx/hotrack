import type { IllustrationKey } from '../types';

interface ProductArtworkProps {
  kind: IllustrationKey;
  className?: string;
}

/**
 * Art-directed woodblock-inspired SVG emblems matching the site's Porcelain, Pine,
 * Vermilion, Jade, and Ochre palette. Always marked aria-hidden="true" because the
 * accompanying product heading carries the accessible name.
 */
export function ProductArtwork({ kind, className }: ProductArtworkProps) {
  const baseProps = {
    viewBox: '0 0 120 88',
    fill: 'none',
    xmlns: 'http://www.w3.org/2000/svg',
    'aria-hidden': true as const,
    className,
  };

  switch (kind) {
    case 'kitchen':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EDF3F0" />
          <circle cx="92" cy="24" r="18" fill="#E3ECE7" />
          <rect x="24" y="42" width="56" height="28" rx="7" fill="#132A23" />
          <path d="M20 42h64" stroke="#132A23" strokeWidth="4" strokeLinecap="round" />
          <path d="M44 34h16" stroke="#C73E2A" strokeWidth="4" strokeLinecap="round" />
          <path d="M80 49h14a4 4 0 0 1 0 8H80" stroke="#132A23" strokeWidth="4" />
          <path d="M40 28c0-5 4-5 4-10M54 26c0-5 4-5 4-10M66 28c0-5 4-5 4-10" stroke="#1F6E58" strokeWidth="2.8" strokeLinecap="round" />
          <rect x="34" y="51" width="22" height="4" rx="2" fill="#F6F8F7" opacity="0.6" />
        </svg>
      );
    case 'storage':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EDF3F0" />
          <rect x="20" y="20" width="80" height="50" rx="8" fill="#FFFFFF" stroke="#132A23" strokeWidth="3" />
          <line x1="20" y1="45" x2="100" y2="45" stroke="#132A23" strokeWidth="2.5" />
          <line x1="60" y1="20" x2="60" y2="70" stroke="#132A23" strokeWidth="2.5" />
          <rect x="33" y="30" width="14" height="5" rx="2.5" fill="#1F6E58" />
          <rect x="73" y="30" width="14" height="5" rx="2.5" fill="#C73E2A" />
          <rect x="33" y="55" width="14" height="5" rx="2.5" fill="#C4842D" />
          <rect x="73" y="55" width="14" height="5" rx="2.5" fill="#132A23" />
        </svg>
      );
    case 'warmth':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#F4EFEA" />
          <circle cx="60" cy="44" r="28" fill="#EBDCD2" />
          <rect x="34" y="26" width="52" height="38" rx="18" fill="#C73E2A" />
          <rect x="44" y="35" width="32" height="20" rx="10" fill="#F6F8F7" opacity="0.22" />
          <path d="M51 45c2-4 5-4 7 0s5 4 7 0 4-4 5 0" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" />
          <circle cx="60" cy="22" r="5" fill="#132A23" />
        </svg>
      );
    case 'festival':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#F6EEEC" />
          <line x1="60" y1="10" x2="60" y2="20" stroke="#132A23" strokeWidth="3" />
          <ellipse cx="60" cy="44" rx="25" ry="22" fill="#C73E2A" />
          <ellipse cx="60" cy="44" rx="12" ry="22" stroke="#F4D39B" strokeWidth="2.2" />
          <rect x="49" y="19" width="22" height="6" rx="2" fill="#C4842D" />
          <rect x="49" y="63" width="22" height="6" rx="2" fill="#C4842D" />
          <path d="M55 69v10M60 69v12M65 69v10" stroke="#C73E2A" strokeWidth="2.6" strokeLinecap="round" />
        </svg>
      );
    case 'craft':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EEF3F0" />
          <circle cx="48" cy="46" r="22" fill="#1F6E58" />
          <circle cx="48" cy="46" r="10" fill="#EDF3F0" />
          <rect x="64" y="22" width="32" height="44" rx="6" fill="#C4842D" />
          <path d="M72 34h16M72 44h16M72 54h10" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );
    case 'desk':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#ECF2F1" />
          <rect x="22" y="58" width="76" height="8" rx="4" fill="#132A23" />
          <rect x="30" y="24" width="36" height="30" rx="5" fill="#FFFFFF" stroke="#132A23" strokeWidth="3" />
          <path d="M38 35h20M38 43h12" stroke="#1F6E58" strokeWidth="3" strokeLinecap="round" />
          <rect x="74" y="34" width="16" height="20" rx="4" fill="#C73E2A" />
          <line x1="79" y1="22" x2="79" y2="34" stroke="#132A23" strokeWidth="3" strokeLinecap="round" />
          <line x1="85" y1="26" x2="85" y2="34" stroke="#C4842D" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );
    case 'pet':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#F2F1EC" />
          <circle cx="42" cy="34" r="7" fill="#C4842D" />
          <circle cx="57" cy="26" r="7" fill="#C4842D" />
          <circle cx="72" cy="34" r="7" fill="#C4842D" />
          <path d="M40 54c0-9 8-16 17-16s17 7 17 16c0 7-5 12-17 12s-17-5-17-12Z" fill="#132A23" />
          <circle cx="88" cy="58" r="10" fill="#1F6E58" opacity="0.25" />
        </svg>
      );
    case 'baby':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EFF3F4" />
          <circle cx="60" cy="40" r="20" fill="#FFFFFF" stroke="#132A23" strokeWidth="3" />
          <circle cx="53" cy="38" r="2.8" fill="#132A23" />
          <circle cx="67" cy="38" r="2.8" fill="#132A23" />
          <path d="M54 47c3 3 9 3 12 0" stroke="#C73E2A" strokeWidth="3" strokeLinecap="round" />
          <path d="M36 66h48" stroke="#1F6E58" strokeWidth="6" strokeLinecap="round" />
        </svg>
      );
    case 'beauty':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#F5EFF0" />
          <rect x="30" y="34" width="22" height="36" rx="5" fill="#132A23" />
          <rect x="34" y="20" width="14" height="14" rx="3" fill="#C73E2A" />
          <circle cx="76" cy="48" r="19" fill="#FFFFFF" stroke="#132A23" strokeWidth="3" />
          <circle cx="76" cy="48" r="11" fill="#E8C6BF" />
        </svg>
      );
    case 'gadget':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EBF1F0" />
          <rect x="34" y="18" width="52" height="52" rx="12" fill="#132A23" />
          <rect x="42" y="26" width="36" height="24" rx="5" fill="#1F6E58" />
          <circle cx="48" cy="59" r="3.5" fill="#F6F8F7" />
          <circle cx="60" cy="59" r="3.5" fill="#C73E2A" />
          <circle cx="72" cy="59" r="3.5" fill="#F6F8F7" />
        </svg>
      );
    case 'bag':
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EEF2F0" />
          <path d="M46 30v-4a14 14 0 0 1 28 0v4" stroke="#132A23" strokeWidth="3.5" strokeLinecap="round" />
          <rect x="32" y="30" width="56" height="40" rx="9" fill="#1F6E58" />
          <rect x="44" y="42" width="32" height="6" rx="3" fill="#F6F8F7" opacity="0.85" />
          <circle cx="60" cy="57" r="4" fill="#C4842D" />
        </svg>
      );
    case 'home_general':
    default:
      return (
        <svg {...baseProps}>
          <rect width="120" height="88" rx="10" fill="#EEF3F0" />
          <path d="M24 44L60 18l36 26" stroke="#132A23" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
          <rect x="34" y="42" width="52" height="28" rx="5" fill="#FFFFFF" stroke="#132A23" strokeWidth="3" />
          <rect x="52" y="50" width="16" height="20" rx="2" fill="#C73E2A" />
        </svg>
      );
  }
}
