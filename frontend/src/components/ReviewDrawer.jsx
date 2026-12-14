import React, { useEffect, useState } from 'react';
import ReactDiffViewer, { DiffMethod } from 'react-diff-viewer-continued';
import {
  X,
  GitMerge,
  Trash2,
  GitBranch,
  FileCode2,
  ShieldCheck,
  AlertTriangle,
  ShieldAlert,
  Loader2,
} from 'lucide-react';
import { parseUnifiedDiff } from '../types';

export function ReviewDrawer({ task, theme = 'light', onClose, onMerge, onReject }) {
  const [submitting, setSubmitting] = useState(null); // 'merge' | 'reject' | null

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  if (!task) return null;

  const parsed =
    task.old_code !== undefined || task.new_code !== undefined
      ? { oldCode: task.old_code || '', newCode: task.new_code || '' }
      : parseUnifiedDiff(task.git_diff);

  const verdict = task.reviewer_verdict;
  const risk = task.risk_score || verdict?.risk_score;

  const handleMerge = async () => {
    setSubmitting('merge');
    const ok = await onMerge(task.task_id);
    setSubmitting(null);
    if (ok) onClose();
  };

  const handleReject = async () => {
    setSubmitting('reject');
    const ok = await onReject(task.task_id);
    setSubmitting(null);
    if (ok) onClose();
  };

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/40 dark:bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-5xl bg-white dark:bg-slate-900 border-l border-slate-200 dark:border-slate-800 h-full flex flex-col shadow-2xl transition-colors duration-200">
        {/* Drawer Header */}
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-4 bg-slate-50/70 dark:bg-slate-900">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs px-2 py-0.5 rounded bg-indigo-50 dark:bg-slate-800 text-indigo-700 dark:text-indigo-300 border border-indigo-200/70 dark:border-slate-700">
                {task.task_id}
              </span>
              <span className="inline-flex items-center gap-1 font-mono text-xs text-slate-500 dark:text-slate-400">
                <GitBranch className="w-3.5 h-3.5" />
                {task.branch_name || `swarm/${task.task_id}`}
              </span>
              {risk && (
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-semibold border ${
                    risk === 'LOW'
                      ? 'bg-emerald-50 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-500/30'
                      : risk === 'MEDIUM'
                      ? 'bg-amber-50 dark:bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-500/30'
                      : 'bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-500/30'
                  }`}
                >
                  {risk === 'LOW' ? (
                    <ShieldCheck className="w-3.5 h-3.5" />
                  ) : risk === 'MEDIUM' ? (
                    <AlertTriangle className="w-3.5 h-3.5" />
                  ) : (
                    <ShieldAlert className="w-3.5 h-3.5" />
                  )}
                  Reviewer Risk: {risk}
                </span>
              )}
            </div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              {task.description}
            </h2>
            {task.target_file && (
              <div className="inline-flex items-center gap-1.5 text-xs font-mono text-slate-500 dark:text-slate-400">
                <FileCode2 className="w-3.5 h-3.5 text-indigo-500 dark:text-indigo-400" />
                {task.target_file}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-200/60 dark:hover:bg-slate-800 transition"
            aria-label="Close Review Drawer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Scrollable Content: Reviewer Verdict + Thought Timeline + Side-by-Side Diff */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {verdict?.notes && (
            <div className="rounded-xl bg-slate-50 dark:bg-slate-950/80 border border-slate-200 dark:border-slate-800 p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                1.5B Reviewer Agent Audit Notes
              </h3>
              <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
                {verdict.notes}
              </p>
            </div>
          )}

          {/* Explainability Timeline */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2.5">
              Explainability Timeline (Plain-English Reasoning)
            </h3>
            {!task.thought_logs || task.thought_logs.length === 0 ? (
              <p className="text-xs text-slate-500">No reasoning traces logged for this task yet.</p>
            ) : (
              <div className="space-y-2">
                {task.thought_logs.map((log, i) => (
                  <div
                    key={i}
                    className="rounded-lg bg-slate-50/90 dark:bg-slate-950/70 border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold uppercase text-indigo-600 dark:text-indigo-300">
                        {log.agent_role} • Step {log.step_number ?? i + 1}
                      </span>
                      {log.timestamp && (
                        <span className="text-slate-400 dark:text-slate-500 font-mono">
                          {log.timestamp}
                        </span>
                      )}
                    </div>
                    <p className="text-slate-800 dark:text-slate-200">{log.human_explanation}</p>
                    {log.why_this_decision && (
                      <p className="text-slate-500 dark:text-slate-400">
                        Why: {log.why_this_decision}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Side-by-Side Git Diff Viewer */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2.5">
              Side-by-Side Git Diff ({task.target_file || 'Worktree Changes'})
            </h3>
            <div className="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 text-xs">
              {parsed.oldCode || parsed.newCode ? (
                <ReactDiffViewer
                  oldValue={parsed.oldCode}
                  newValue={parsed.newCode}
                  splitView={true}
                  useDarkTheme={theme === 'dark'}
                  compareMethod={DiffMethod.WORDS}
                  leftTitle="main (Before)"
                  rightTitle={`${task.branch_name || 'swarm'} (After)`}
                />
              ) : (
                <div className="p-6 text-center text-slate-500 bg-slate-50 dark:bg-slate-950">
                  No diff available yet for this task. Diff appears once the Coder agent writes to the worktree.
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Governance Action Footer */}
        <div className="px-6 py-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50/90 dark:bg-slate-950/80 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Human-in-the-Loop Governance: Dry-run conflict check (
            <code className="text-slate-700 dark:text-slate-300 font-mono">
              git merge --no-commit --no-ff
            </code>
            ) runs before merging into{' '}
            <code className="text-slate-700 dark:text-slate-300 font-mono">main</code>.
          </p>
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={submitting !== null}
              onClick={handleReject}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-rose-50 hover:bg-rose-100 dark:bg-rose-600/20 dark:hover:bg-rose-600/30 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-500/40 disabled:opacity-50 transition"
            >
              {submitting === 'reject' ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Trash2 className="w-4 h-4" />
              )}
              Reject & Clean Worktree
            </button>
            <button
              type="button"
              disabled={submitting !== null}
              onClick={handleMerge}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50 transition shadow-sm shadow-emerald-500/20"
            >
              {submitting === 'merge' ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <GitMerge className="w-4 h-4" />
              )}
              Approve & Merge
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
