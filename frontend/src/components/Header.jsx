import React from 'react';
import {
  Cpu,
  Plus,
  Terminal,
  ShieldCheck,
  Sun,
  Moon,
  Wifi,
  WifiOff,
  PlayCircle,
} from 'lucide-react';

export function Header({
  theme,
  onToggleTheme,
  connectionStatus,
  mode,
  onToggleMode,
  onOpenNewTask,
  isTerminalOpen,
  onToggleTerminal,
  lastUpdated,
}) {
  const isDark = theme === 'dark';

  return (
    <header className="border-b border-slate-200/80 dark:border-slate-800 bg-white/85 dark:bg-slate-900/85 backdrop-blur-md sticky top-0 z-30 shadow-sm shadow-slate-200/40 dark:shadow-none transition-colors duration-200">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-4">
        {/* Brand & Air-Gapped Status */}
        <div className="flex items-center gap-3.5">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/25">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                DevSwarm Local
              </h1>
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-500/30">
                <ShieldCheck className="w-3 h-3" />
                Air-Gapped • $0.00 API Cost
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Git Worktree Isolation • Native Subprocess Pytest • Ollama (Qwen2.5-Coder 3B / 1.5B)
            </p>
          </div>
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Manual Light / Dark Theme Toggle */}
          <button
            type="button"
            onClick={onToggleTheme}
            title={isDark ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
            aria-label={isDark ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 bg-slate-100/80 hover:bg-slate-200/80 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 transition"
          >
            {isDark ? (
              <>
                <Sun className="w-3.5 h-3.5 text-amber-400" />
                <span>Light</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5 text-indigo-600" />
                <span>Dark</span>
              </>
            )}
          </button>

          {/* Polling & Mode Controls */}
          <button
            type="button"
            onClick={onToggleMode}
            title="Switch between Live FastAPI 1s Polling and Built-in Demo Data"
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              mode === 'demo'
                ? 'bg-amber-50 dark:bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-500/30 hover:bg-amber-100 dark:hover:bg-amber-500/25'
                : connectionStatus === 'connected'
                ? 'bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-500/30 hover:bg-emerald-100 dark:hover:bg-emerald-500/25'
                : 'bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-500/30 hover:bg-rose-100 dark:hover:bg-rose-500/25'
            }`}
          >
            {mode === 'demo' ? (
              <>
                <PlayCircle className="w-3.5 h-3.5" />
                Demo Mode (Switch to Live)
              </>
            ) : connectionStatus === 'connected' ? (
              <>
                <Wifi className="w-3.5 h-3.5" />
                Live 1s Poll {lastUpdated ? `• ${lastUpdated}` : ''}
              </>
            ) : (
              <>
                <WifiOff className="w-3.5 h-3.5" />
                FastAPI Offline (Try Demo)
              </>
            )}
          </button>

          <button
            type="button"
            onClick={onToggleTerminal}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              isTerminalOpen
                ? 'bg-indigo-50 dark:bg-indigo-600/25 text-indigo-700 dark:text-indigo-200 border-indigo-200 dark:border-indigo-500/50'
                : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700'
            }`}
          >
            <Terminal className="w-3.5 h-3.5" />
            Terminal of Thought
          </button>

          <button
            type="button"
            onClick={onOpenNewTask}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white shadow-sm shadow-indigo-500/25 transition"
          >
            <Plus className="w-4 h-4" />
            New Task
          </button>
        </div>
      </div>
    </header>
  );
}
