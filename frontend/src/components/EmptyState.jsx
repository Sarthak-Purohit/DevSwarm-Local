import React from 'react';
import { FlaskConical, GitBranch, Plus, ShieldCheck, Sparkles } from 'lucide-react';

const POINTERS = [
  { Icon: GitBranch, label: 'Isolated worktrees' },
  { Icon: FlaskConical, label: 'Native pytest' },
  { Icon: ShieldCheck, label: 'Human merge gate' },
];

export function EmptyState({ onNewTask }) {
  return (
    <section className="panel relative overflow-hidden px-6 py-14 sm:py-20 text-center">
      <div
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_90%_at_50%_0%,rgba(99,102,241,0.14),transparent_70%)] dark:bg-[radial-gradient(70%_90%_at_50%_0%,rgba(99,102,241,0.2),transparent_70%)]"
        aria-hidden
      />

      <div className="relative mx-auto w-fit">
        <div className="absolute inset-0 rounded-[22px] bg-indigo-500/25 blur-2xl" aria-hidden />
        <div className="relative h-14 w-14 rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-500/25 ring-1 ring-white/20">
          <Sparkles className="w-6 h-6 text-white" />
        </div>
      </div>

      <h2 className="relative mt-5 text-lg font-semibold tracking-tight text-slate-900 dark:text-white">
        No swarm activity yet
      </h2>
      <p className="relative mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-500 dark:text-slate-400">
        Submit a request and the Planner will scan the repository&apos;s AST, split it into subtasks, and provision an
        isolated Git worktree for each one.
      </p>

      <button type="button" onClick={onNewTask} className="btn-primary relative mt-6">
        <Plus className="w-4 h-4" />
        New task
      </button>

      <div className="relative mt-6 flex flex-wrap items-center justify-center gap-2">
        {POINTERS.map(({ Icon, label }) => (
          <span
            key={label}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white/70 px-2.5 py-1 text-[11px] font-medium text-slate-500 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-slate-400"
          >
            <Icon className="w-3 h-3" />
            {label}
          </span>
        ))}
      </div>
    </section>
  );
}