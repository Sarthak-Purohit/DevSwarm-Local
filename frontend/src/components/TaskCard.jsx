import React from 'react';
import { GitBranch, FileCode2, CheckCircle2, XCircle, Loader2, Clock } from 'lucide-react';
import { RISK_STYLES, ROLE_STYLES, STAGE_STYLES } from '../theme';

function PytestStatus({ task }) {
  const status = task.pytest_status;
  if (status === 'passed') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
        <CheckCircle2 className="w-3.5 h-3.5" />
        passed
      </span>
    );
  }
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-rose-600 dark:text-rose-400">
        <XCircle className="w-3.5 h-3.5" />
        failed
      </span>
    );
  }
  if (status === 'running' || task.status === 'testing') {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-amber-600 dark:text-amber-300">
        <Loader2 className="w-3.5 h-3.5 animate-spin" />
        running
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 text-[11px] text-slate-400 dark:text-slate-500">
      <Clock className="w-3.5 h-3.5" />
      pending
    </span>
  );
}

/** Three pips showing how many self-healing attempts have been used. */
function RetryPips({ retries, maxRetries }) {
  if (retries <= 0) return null;
  const exhausted = retries >= maxRetries;
  return (
    <span
      className="inline-flex items-center gap-[3px]"
      title={`Self-healing attempt ${retries} of ${maxRetries}`}
      aria-label={`Self-healing attempt ${retries} of ${maxRetries}`}
    >
      {Array.from({ length: maxRetries }).map((_, i) => (
        <span
          key={i}
          className={`w-1.5 h-1.5 rounded-full ${
            i < retries
              ? exhausted
                ? 'bg-rose-500'
                : 'bg-amber-400'
              : 'bg-slate-200 dark:bg-white/10'
          }`}
        />
      ))}
    </span>
  );
}

export function TaskCard({ task, isSelected, onSelect }) {
  const risk = task.risk_score || task.reviewer_verdict?.risk_score;
  const riskConfig = risk ? RISK_STYLES[risk] : null;
  const roleConfig = task.role ? ROLE_STYLES[task.role] : null;
  const stage = STAGE_STYLES[task.status] || STAGE_STYLES.queued;
  const retries = task.retry_count ?? 0;
  const maxRetries = task.max_retries ?? 3;
  const isWorking = task.status === 'coding' || task.status === 'testing';

  return (
    <button
      type="button"
      onClick={() => onSelect(task)}
      className={`group relative w-full text-left rounded-xl pl-4 pr-3.5 py-3 border overflow-hidden transition-all duration-200 animate-rise-in
        bg-white hover:-translate-y-0.5 shadow-card hover:shadow-card-hover
        dark:bg-ink-800/80 dark:shadow-none dark:hover:bg-ink-700/80 ${
          isSelected
            ? 'border-indigo-400 ring-2 ring-indigo-500/25 dark:border-indigo-400/70'
            : 'border-slate-200/90 hover:border-slate-300 dark:border-white/[0.07] dark:hover:border-white/[0.16]'
        }`}
    >
      {/* Stage accent stripe */}
      <span className={`absolute left-0 inset-y-0 w-[3px] ${stage.stripe}`} aria-hidden />

      {/* Top row: ID + role + risk */}
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400 truncate">{task.task_id}</span>
        <div className="flex items-center gap-1 shrink-0">
          {roleConfig ? (
            <span className={`chip ${roleConfig.chip}`} title={task.role}>
              <roleConfig.Icon className="w-3 h-3" />
              {roleConfig.label}
            </span>
          ) : (
            task.role && (
              <span className="chip border-slate-200 bg-slate-50 text-slate-600 dark:border-white/10 dark:bg-white/5 dark:text-slate-300">
                {task.role}
              </span>
            )
          )}
          {riskConfig && (
            <span className={`chip ${riskConfig.chip}`} title={`Reviewer risk: ${risk}`}>
              <riskConfig.Icon className="w-3 h-3" />
              {riskConfig.label}
            </span>
          )}
        </div>
      </div>

      {/* Description */}
      <p className="text-[13px] text-slate-800 dark:text-slate-100 font-medium leading-snug line-clamp-3 mb-2.5">
        {task.description}
      </p>

      {/* Target file */}
      {task.target_file && (
        <div
          className="flex items-center gap-1.5 px-2 py-1.5 rounded-md bg-slate-50 border border-slate-200/70 dark:bg-black/25 dark:border-white/[0.05] mb-2.5"
          title={task.target_file}
        >
          <FileCode2 className="w-3.5 h-3.5 text-slate-400 dark:text-slate-500 shrink-0" />
          {/* dir=rtl keeps the file name visible and truncates the leading folders instead */}
          <span className="font-mono text-[11px] text-slate-600 dark:text-slate-300 truncate [direction:rtl] text-left">
            <bdi>{task.target_file}</bdi>
          </span>
        </div>
      )}

      {/* Footer: branch + retries + pytest */}
      <div className="flex items-center justify-between gap-3">
        <span
          className="inline-flex items-center gap-1 min-w-0 font-mono text-[10.5px] text-slate-400 dark:text-slate-500"
          title={task.branch_name || `swarm/${task.task_id}`}
        >
          <GitBranch className="w-3 h-3 shrink-0" />
          <span className="truncate">{task.branch_name || `swarm/${task.task_id}`}</span>
        </span>
        <div className="flex items-center gap-2 shrink-0">
          <RetryPips retries={retries} maxRetries={maxRetries} />
          <PytestStatus task={task} />
        </div>
      </div>

      {/* Activity sweep while an agent is working on this card */}
      {isWorking && (
        <span className="absolute bottom-0 inset-x-0 h-[2px] overflow-hidden" aria-hidden>
          <span className={`block h-full w-1/3 rounded-full ${stage.bar} opacity-80 animate-sweep`} />
        </span>
      )}
    </button>
  );
}
