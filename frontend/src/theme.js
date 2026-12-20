import {
  Inbox,
  Code2,
  FlaskConical,
  ScanSearch,
  GitMerge,
  LifeBuoy,
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  Server,
  LayoutTemplate,
} from 'lucide-react';

/**
 * Visual tokens for every pipeline stage. Class names are written out in full
 * so Tailwind's content scanner can see them.
 */
export const STAGE_STYLES = {
  queued: {
    Icon: Inbox,
    hint: 'Waiting for a free agent',
    dot: 'bg-slate-400',
    text: 'text-slate-600 dark:text-slate-300',
    iconWrap: 'bg-slate-100 text-slate-600 dark:bg-slate-400/10 dark:text-slate-300',
    stripe: 'bg-slate-300 dark:bg-slate-600',
    bar: 'bg-slate-400',
    glow: 'from-slate-400/20',
  },
  coding: {
    Icon: Code2,
    hint: 'Coder agent writing in its worktree',
    dot: 'bg-sky-400',
    text: 'text-sky-700 dark:text-sky-300',
    iconWrap: 'bg-sky-50 text-sky-600 dark:bg-sky-400/10 dark:text-sky-300',
    stripe: 'bg-sky-400',
    bar: 'bg-sky-400',
    glow: 'from-sky-400/25',
  },
  testing: {
    Icon: FlaskConical,
    hint: 'Native pytest + self-healing loop',
    dot: 'bg-amber-400',
    text: 'text-amber-700 dark:text-amber-300',
    iconWrap: 'bg-amber-50 text-amber-600 dark:bg-amber-400/10 dark:text-amber-300',
    stripe: 'bg-amber-400',
    bar: 'bg-amber-400',
    glow: 'from-amber-400/25',
  },
  review: {
    Icon: ScanSearch,
    hint: 'Reviewer agent auditing the diff',
    dot: 'bg-violet-400',
    text: 'text-violet-700 dark:text-violet-300',
    iconWrap: 'bg-violet-50 text-violet-600 dark:bg-violet-400/10 dark:text-violet-300',
    stripe: 'bg-violet-400',
    bar: 'bg-violet-400',
    glow: 'from-violet-400/25',
  },
  ready_to_merge: {
    Icon: GitMerge,
    hint: 'Waiting for your approval',
    dot: 'bg-emerald-400',
    text: 'text-emerald-700 dark:text-emerald-300',
    iconWrap: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-400/10 dark:text-emerald-300',
    stripe: 'bg-emerald-400',
    bar: 'bg-emerald-400',
    glow: 'from-emerald-400/25',
  },
  needs_human_help: {
    Icon: LifeBuoy,
    hint: 'Self-healing retries exhausted',
    dot: 'bg-rose-500',
    text: 'text-rose-700 dark:text-rose-300',
    iconWrap: 'bg-rose-50 text-rose-600 dark:bg-rose-400/10 dark:text-rose-300',
    stripe: 'bg-rose-500',
    bar: 'bg-rose-500',
    glow: 'from-rose-400/25',
  },
};

export const RISK_STYLES = {
  LOW: {
    label: 'Low',
    Icon: ShieldCheck,
    chip: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-400/10 dark:text-emerald-300 dark:border-emerald-400/20',
    callout: 'border-emerald-200 bg-emerald-50/70 dark:border-emerald-400/20 dark:bg-emerald-400/[0.06]',
    accent: 'text-emerald-600 dark:text-emerald-300',
  },
  MEDIUM: {
    label: 'Medium',
    Icon: AlertTriangle,
    chip: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:border-amber-400/20',
    callout: 'border-amber-200 bg-amber-50/70 dark:border-amber-400/20 dark:bg-amber-400/[0.06]',
    accent: 'text-amber-600 dark:text-amber-300',
  },
  HIGH: {
    label: 'High',
    Icon: ShieldAlert,
    chip: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:border-rose-400/20',
    callout: 'border-rose-200 bg-rose-50/70 dark:border-rose-400/20 dark:bg-rose-400/[0.06]',
    accent: 'text-rose-600 dark:text-rose-300',
  },
};

export const ROLE_STYLES = {
  BACKEND_DATA: {
    label: 'Backend',
    Icon: Server,
    chip: 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-400/10 dark:text-purple-300 dark:border-purple-400/20',
  },
  FRONTEND_UI: {
    label: 'Frontend',
    Icon: LayoutTemplate,
    chip: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-400/10 dark:text-sky-300 dark:border-sky-400/20',
  },
};

/** Agent roles as they appear in thought logs. */
export const AGENT_STYLES = {
  planner: {
    label: 'Planner',
    text: 'text-purple-600 dark:text-purple-300',
    dot: 'bg-purple-400',
    chip: 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-400/10 dark:text-purple-300 dark:border-purple-400/20',
    // Terminal is always dark, so it gets its own fixed palette.
    term: 'text-purple-300 border-purple-400/25 bg-purple-400/10',
    termRail: 'bg-purple-400',
  },
  test_writer: {
    label: 'Test Writer',
    text: 'text-amber-600 dark:text-amber-300',
    dot: 'bg-amber-400',
    chip: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:border-amber-400/20',
    term: 'text-amber-300 border-amber-400/25 bg-amber-400/10',
    termRail: 'bg-amber-400',
  },
  coder: {
    label: 'Coder',
    text: 'text-sky-600 dark:text-sky-300',
    dot: 'bg-sky-400',
    chip: 'bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-400/10 dark:text-sky-300 dark:border-sky-400/20',
    term: 'text-sky-300 border-sky-400/25 bg-sky-400/10',
    termRail: 'bg-sky-400',
  },
  reviewer: {
    label: 'Reviewer',
    text: 'text-emerald-600 dark:text-emerald-300',
    dot: 'bg-emerald-400',
    chip: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-400/10 dark:text-emerald-300 dark:border-emerald-400/20',
    term: 'text-emerald-300 border-emerald-400/25 bg-emerald-400/10',
    termRail: 'bg-emerald-400',
  },
};

export function agentStyle(role) {
  return AGENT_STYLES[String(role || 'coder').toLowerCase()] || AGENT_STYLES.coder;
}

/** Show only the clock part of timestamps like "2025-01-01 14:21:03" or ISO strings. */
export function formatTime(timestamp) {
  if (!timestamp) return '';
  const match = String(timestamp).match(/(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[AP]M)?)/i);
  return match ? match[1] : String(timestamp);
}
