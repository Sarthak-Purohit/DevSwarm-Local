import React from 'react';
import {
  Cpu,
  Plus,
  Terminal,
  ShieldCheck,
  Sparkles,
  Wifi,
  WifiOff,
  PlayCircle,
} from 'lucide-react';

export function Header({
  telemetry,
  connectionStatus,
  mode,
  onToggleMode,
  onOpenNewTask,
  isTerminalOpen,
  onToggleTerminal,
  lastUpdated,
}) {
  const tokensBefore = telemetry?.tokens_before ?? 7705;
  const tokensAfter = telemetry?.tokens_after ?? 822;
  const tokensSaved = telemetry?.tokens_saved ?? Math.max(0, tokensBefore - tokensAfter);
  const percentSaved =
    telemetry?.percent_saved ??
    (tokensBefore > 0 ? ((tokensSaved / tokensBefore) * 100).toFixed(1) : '0.0');

  return (
    <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-30">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
        {/* Brand & Air-Gapped Status */}
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-white">DevSwarm Local</h1>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                <ShieldCheck className="w-3 h-3" />
                Air-Gapped • $0.00 API Cost
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Git Worktree Isolation • Native Subprocess Pytest • Ollama (Qwen2.5-Coder 3B / 1.5B)
            </p>
          </div>
        </div>

        {/* Token / Cost Savings Telemetry */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="hidden lg:flex items-center gap-4 px-3.5 py-1.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs">
            <div className="flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-amber-400" />
              <span className="text-slate-400">AST Compression:</span>
              <span className="font-semibold text-emerald-400">{percentSaved}% saved</span>
            </div>
            <div className="h-3.5 w-px bg-slate-800" />
            <div>
              <span className="text-slate-400">Context: </span>
              <span className="font-mono text-slate-200">{tokensAfter.toLocaleString()}</span>
              <span className="text-slate-500"> / 4,096 tok</span>
            </div>
            <div className="h-3.5 w-px bg-slate-800" />
            <div>
              <span className="text-slate-400">Saved: </span>
              <span className="font-mono text-indigo-300">{tokensSaved.toLocaleString()} tok</span>
            </div>
          </div>

          {/* Polling & Mode Controls */}
          <button
            type="button"
            onClick={onToggleMode}
            title="Switch between Live FastAPI 1s Polling and Built-in Demo Data"
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              mode === 'demo'
                ? 'bg-amber-500/15 text-amber-300 border-amber-500/30 hover:bg-amber-500/25'
                : connectionStatus === 'connected'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30 hover:bg-emerald-500/25'
                : 'bg-rose-500/15 text-rose-300 border-rose-500/30 hover:bg-rose-500/25'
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
                ? 'bg-indigo-600/25 text-indigo-200 border-indigo-500/50'
                : 'bg-slate-800 text-slate-200 border-slate-700 hover:bg-slate-700'
            }`}
          >
            <Terminal className="w-3.5 h-3.5" />
            Terminal of Thought
          </button>

          <button
            type="button"
            onClick={onOpenNewTask}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow-sm shadow-indigo-950/50 transition"
          >
            <Plus className="w-4 h-4" />
            New Task
          </button>
        </div>
      </div>
    </header>
  );
}
