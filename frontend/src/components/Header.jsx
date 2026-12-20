import React from 'react';
import { Plus, Terminal, ShieldCheck, Sun, Moon } from 'lucide-react';

function Logo() {
  return (
    <div className="relative shrink-0">
      <div className="absolute inset-0 rounded-xl bg-indigo-500 blur-lg opacity-40 dark:opacity-50" aria-hidden />
      <div className="relative h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center shadow-[inset_0_1px_0_rgba(255,255,255,0.25)]">
        <svg viewBox="0 0 32 32" className="w-7 h-7" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <circle cx="10" cy="9.5" r="2.5" />
          <circle cx="10" cy="22.5" r="2.5" />
          <circle cx="22" cy="12" r="2.5" />
          <path d="M10 12v8M22 14.5c0 4-5 3.5-9.5 5.5" />
        </svg>
      </div>
    </div>
  );
}

function ConnectionPill({ mode, connectionStatus, lastUpdated }) {
  let dot = 'bg-slate-400';
  let label = 'Connecting…';
  let pulse = false;

  if (mode === 'demo') {
    dot = 'bg-amber-400';
    label = 'Demo data';
  } else if (connectionStatus === 'connected') {
    dot = 'bg-emerald-400';
    label = lastUpdated ? `Live · ${lastUpdated}` : 'Live';
    pulse = true;
  } else if (connectionStatus === 'offline') {
    dot = 'bg-rose-500';
    label = 'Backend offline';
  }

  return (
    <span
      className="hidden lg:inline-flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 font-mono tabular-nums"
      title="Dashboard polls GET /api/tasks every second in Live mode"
    >
      <span className="relative flex h-2 w-2">
        {pulse && <span className={`absolute inline-flex h-full w-full rounded-full ${dot} opacity-60 animate-ping`} />}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${dot}`} />
      </span>
      {label}
    </span>
  );
}

export function Header({
  theme,
  onToggleTheme,
  connectionStatus,
  mode,
  onSetMode,
  onOpenNewTask,
  isTerminalOpen,
  onToggleTerminal,
  lastUpdated,
}) {
  const isDark = theme === 'dark';

  const segment = (value, label) => (
    <button
      type="button"
      onClick={() => onSetMode(value)}
      aria-pressed={mode === value}
      className={`px-3 h-7 rounded-md text-xs font-medium transition ${
        mode === value
          ? 'bg-white text-slate-900 shadow-sm dark:bg-white/[0.12] dark:text-white'
          : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
      }`}
    >
      {label}
    </button>
  );

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 dark:border-white/[0.06] bg-white/75 dark:bg-ink-950/70 backdrop-blur-xl">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        {/* Brand */}
        <div className="flex items-center gap-3.5 min-w-0 shrink-0 max-w-[55vw]">
          <Logo />
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <h1 className="text-[17px] font-semibold tracking-tight text-slate-900 dark:text-white whitespace-nowrap truncate">
                DevSwarm <span className="text-slate-400 dark:text-slate-500 font-normal">Local</span>
              </h1>
              <span className="hidden lg:inline-flex chip rounded-full px-2 border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-400/20 dark:bg-emerald-400/10 dark:text-emerald-300">
                <ShieldCheck className="w-3 h-3" />
                Air-gapped · $0.00 API cost
              </span>
            </div>
            <p className="hidden xl:block text-[11.5px] text-slate-500 dark:text-slate-500 font-mono truncate mt-0.5">
              git worktrees · native pytest · ollama qwen2.5-coder 3b / 1.5b
            </p>
          </div>
        </div>

        {/* Controls */}
        <div className="flex items-center gap-2.5 shrink-0">
          <ConnectionPill mode={mode} connectionStatus={connectionStatus} lastUpdated={lastUpdated} />

          <div
            role="group"
            aria-label="Data source"
            title="Live polls the FastAPI backend every second. Demo uses built-in sample data."
            className="hidden sm:flex items-center p-0.5 h-9 rounded-lg border border-slate-200 bg-slate-100/80 dark:border-white/[0.08] dark:bg-white/[0.03]"
          >
            {segment('live', 'Live')}
            {segment('demo', 'Demo')}
          </div>

          <button
            type="button"
            onClick={onToggleTerminal}
            aria-pressed={isTerminalOpen}
            title="Toggle Terminal of Thought (T)"
            className={`btn-ghost inline-flex ${isTerminalOpen
              ? '!border-indigo-300 !bg-indigo-50 !text-indigo-700 dark:!border-indigo-400/30 dark:!bg-indigo-400/10 dark:!text-indigo-200'
              : ''}`}
          >
            <Terminal className="w-4 h-4" />
            <span className="hidden sm:inline">Terminal</span>
          </button>

          <button
            type="button"
            onClick={onToggleTheme}
            title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
            aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
            className="btn-ghost w-9 px-0"
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          <button type="button" onClick={onOpenNewTask} className="btn-primary pl-2.5 pr-3" title="New task (N)">
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">New task</span>
          </button>
        </div>
      </div>
    </header>
  );
}
