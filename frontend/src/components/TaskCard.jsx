import React from 'react';
import {
  GitBranch,
  FileCode2,
  CheckCircle2,
  XCircle,
  Loader2,
  Clock,
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
} from 'lucide-react';

const RISK_STYLES = {
  LOW: {
    badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    Icon: ShieldCheck,
  },
  MEDIUM: {
    badge: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    Icon: AlertTriangle,
  },
  HIGH: {
    badge: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
    Icon: ShieldAlert,
  },
};

export function TaskCard({ task, isSelected, onSelect }) {
  const risk = task.risk_score || task.reviewer_verdict?.risk_score;
  const riskConfig = risk ? RISK_STYLES[risk] : null;
  const retries = task.retry_count ?? 0;
  const maxRetries = task.max_retries ?? 3;

  const renderPytestIndicator = () => {
    const status = task.pytest_status;
    if (status === 'passed') {
      return (
        <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400">
          <CheckCircle2 className="w-3 h-3" />
          pytest passed
        </span>
      );
    }
    if (status === 'failed') {
      return (
        <span className="inline-flex items-center gap-1 text-[11px] text-rose-400">
          <XCircle className="w-3 h-3" />
          pytest failed
        </span>
      );
    }
    if (status === 'running' || task.status === 'testing') {
      return (
        <span className="inline-flex items-center gap-1 text-[11px] text-amber-300">
          <Loader2 className="w-3 h-3 animate-spin" />
          pytest running
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
        <Clock className="w-3 h-3" />
        pytest pending
      </span>
    );
  };

  return (
    <button
      type="button"
      onClick={() => onSelect(task)}
      className={`w-full text-left rounded-xl p-3.5 border transition-all bg-slate-900/90 hover:bg-slate-800/90 ${
        isSelected
          ? 'border-indigo-500 ring-1 ring-indigo-500/50 shadow-lg shadow-indigo-950/40'
          : 'border-slate-800 hover:border-slate-700'
      }`}
    >
      {/* Top Row: ID + Role + Risk */}
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="font-mono text-[11px] text-slate-400">{task.task_id}</span>
        <div className="flex items-center gap-1.5">
          {task.role && (
            <span
              className={`px-1.5 py-0.5 rounded text-[10px] font-semibold border ${
                task.role === 'FRONTEND_UI'
                  ? 'bg-sky-500/15 text-sky-300 border-sky-500/30'
                  : 'bg-purple-500/15 text-purple-300 border-purple-500/30'
              }`}
            >
              {task.role}
            </span>
          )}
          {riskConfig && (
            <span
              className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold border ${riskConfig.badge}`}
            >
              <riskConfig.Icon className="w-2.5 h-2.5" />
              {risk}
            </span>
          )}
        </div>
      </div>

      {/* Description */}
      <p className="text-xs text-slate-200 font-medium leading-relaxed line-clamp-2 mb-2.5">
        {task.description}
      </p>

      {/* Target file */}
      {task.target_file && (
        <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-slate-950/80 border border-slate-800/80 mb-2.5">
          <FileCode2 className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
          <span className="font-mono text-[11px] text-slate-300 truncate">{task.target_file}</span>
        </div>
      )}

      {/* Footer: Worktree branch, pytest status & retry count */}
      <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-800/80">
        <span className="inline-flex items-center gap-1 font-mono text-[10px] text-slate-400 truncate">
          <GitBranch className="w-3 h-3 text-slate-500 shrink-0" />
          {task.branch_name || `swarm/${task.task_id}`}
        </span>
        <div className="flex items-center gap-2 shrink-0">
          {retries > 0 && (
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
              {retries}/{maxRetries}
            </span>
          )}
          {renderPytestIndicator()}
        </div>
      </div>
    </button>
  );
}
