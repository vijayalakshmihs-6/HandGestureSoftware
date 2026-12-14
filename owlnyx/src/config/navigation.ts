import { BarChart3, Hand, Home, Info, Link2, PlusCircle, Settings, type LucideIcon } from 'lucide-react';

export interface NavItem { label: string; to: string; icon: LucideIcon; keywords?: string }

/** Primary navigation (sidebar and command palette). */
export const sidebarNav: NavItem[] = [
  { label: 'Home', to: '/dashboard', icon: Home, keywords: 'dashboard camera live' },
  { label: 'Gestures', to: '/gestures', icon: Hand, keywords: 'poses built-in custom' },
  { label: 'Record a gesture', to: '/gestures/enroll', icon: PlusCircle, keywords: 'enroll new add train' },
  { label: 'Mappings', to: '/mappings', icon: Link2, keywords: 'actions shortcuts' },
  { label: 'Performance', to: '/performance', icon: BarChart3, keywords: 'stats history sessions fps latency' },
  { label: 'Settings', to: '/settings', icon: Settings, keywords: 'profiles account password devices privacy' },
  { label: 'About', to: '/about', icon: Info, keywords: 'help privacy version shortcuts' },
];

export const pageTitles: Record<string, string> = {
  '/dashboard': 'Home',
  '/gestures': 'Gestures',
  '/gestures/enroll': 'Record a gesture',
  '/mappings': 'Mappings',
  '/performance': 'Performance',
  '/settings': 'Settings',
  '/about': 'About',
};
