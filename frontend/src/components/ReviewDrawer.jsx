import React, { useEffect, useMemo, useState } from 'react';
import ReactDiffViewer, { DiffMethod } from 'react-diff-viewer-continued';
import { X, GitMerge, Trash2, GitBranch, FileCode2, FolderGit2, Loader2, RotateCw, FlaskConical, Bot } from 'lucide-react';
import { FALLBACK_COLUMN, KANBAN_COLUMNS, parseUnifiedDiff } from '../types';
import { RISK_STYLES, ROLE_STYLES, STAGE_STYLES, agentStyle, formatTime } from '../theme';

const STAGE_LABELS = Object.fromEntries([...KANBAN_COLUMNS, FALLBACK_COLUMN].map((c) => [c.id, c.label]));

const MONO = '"JetBrains Mono Variable", "JetBrains Mono", ui-monospace, monospace';

const DIFF_STYLES = {
  variables: {
    dark: {
      diffViewerBackground: '#0a0c12',
      diffViewerColor: '#cbd5e1',
      diffViewerTitleBackground: '#0e1118',
      diffViewerTitleColor: '#94a3b8',
      diffViewerTitleBorderColor: 'rgba(255,255,255,0.06)',
      gutterBackground: '#0c0e15',
      gutterBackgroundDark: '#0c0e15',
      gutterColor: '#475569',
      addedBackground: 'rgba(16,185,129,0.12)',
      addedColor: '#d1fae5',
      addedGutterBackground: 'rgba(16,185,129,0.18)',
      addedGutterColor: '#6ee7b7',
      wordAddedBackground: 'rgba(16,185,129,0.32)',
      removedBackground: 'rgba(244,63,94,0.12)',
      removedColor: '#ffe4e6',
      removedGutterBackground: 'rgba(244,63,94,0.18)',
      removedGutterColor: '#fda4af',
      wordRemovedBackground: 'rgba(244,63,94,0.32)',
      emptyLineBackground: '#0a0c12',
      highlightBackground: 'rgba(99,102,241,0.15)',
      highlightGutterBackground: 'rgba(99,102,241,0.2)',
      codeFoldBackground: '#0e1118',
      codeFoldGutterBackground: '#0e1118',
      codeFoldContentColor: '#64748b',
    },
    light: {
      diffViewerTitleBackground: '#f8fafc',
      diffViewerTitleColor: '#475569',
      diffViewerTitleBorderColor: '#e2e8f0',
      gutterBackground: '#f8fafc',
      emptyLineBackground: '#ffffff',
    },
  },
  contentText: { fontFamily: MONO, fontSize: 12, lineHeight: '20px' },
  lineNumber: { fontFamily: MONO, fontSize: 11 },
  titleBlock: { fontFamily: MONO, fontSize: 11, padding: '8px 12px' },
  gutter: { minWidth: 40, padding: '0 8px' },
};

function countDiffLines(gitDiff) {
  if (!gitDiff || typeof gitDiff !== 'string') return null;
  let added = 0;
  let removed = 0;
  for (const line of gitDiff.split('\n')) {
    if (line.startsWith('+++') || line.startsWith('---')) continue;
    if (line.startsWith('+')) added += 1;
    else if (line.startsWith('-')) removed += 1;
  }
  return { added, removed };
}

function Meta({ Icon, label, children }) {
  return (
    <div className="min-w-0">
      <dt className="flex items-center gap-1.5 text-[10.5px] font-medium uppercase tracking-wider text-slate-400 dark:text-slate-500">
        <Icon className="w-3 h-3" />
        {label}
      </dt>
      <dd className="mt-1 text-xs font-mono text-slate-700 dark:text-slate-200 truncate">{children}</dd>
    </div>
  );
}

export function ReviewDrawer({ task, theme = 'dark', onClose, onMerge, onReject }) {
  const [submitting, setSubmitting] = useState(null); // 'merge' | 'reject' | null
  const [tab, setTab] = useState('diff');

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  const parsed = useMemo(() => {
    if (!task) return { oldCode: '', newCode: '' };
    return task.old_code !== undefined || task.new_code !== undefined
      ? { oldCode: task.old_code || '', newCode: task.new_code || '' }
      : parseUnifiedDiff(task.git_diff);
  }, [task]);

  if (!task) return null;

  const verdict = task.reviewer_verdict;
  const risk = task.risk_score || verdict?.risk_score;
  const riskConfig = risk ? RISK_STYLES[risk] : null;
  const roleConfig = task.role ? ROLE_STYLES[task.role] : null;
  const stage = STAGE_STYLES[task.status] || STAGE_STYLES.queued;
  const logs = task.thought_logs || [];
  const diffStats = countDiffLines(task.git_diff);
  const hasDiff = Boolean(parsed.oldCode || parsed.newCode);
  const branch = task.branch_name || `swarm/${task.task_id}`;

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

  const tabButton = (id, label, count) => (
    <button
      type="button"
      role="tab"
      aria-selected={tab === id}
      onClick={() => setTab(id)}
      className={`relative px-1 pb-2.5 text-[13px] font-medium transition ${
        tab === id
          ? 'text-slate-900 dark:text-white'
          : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
      }`}
    >
      {label}
      {count != null && (
        <span className="ml-1.5 px-1.5 py-0.5 rounded text-[10.5px] font-mono tabular-nums bg-slate-100 text-slate-500 dark:bg-white/[0.07] dark:text-slate-400">
          {count}
        </span>
      )}
      {tab === id && <span className="absolute inset-x-0 -bottom-px h-0.5 rounded-full bg-indigo-500" />}
    </button>
  );

  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal="true" aria-label={`Review ${task.task_id}`}>
      <div className="absolute inset-0 bg-slate-900/40 dark:bg-black/60 backdrop-blur-[3px] animate-fade-in" onClick={onClose} aria-hidden />

      <div className="relative w-full max-w-5xl h-full flex flex-col bg-white dark:bg-ink-900 border-l border-slate-200 dark:border-white/[0.08] shadow-2xl animate-slide-in-right">
        {/* Header */}
        <div className="px-6 pt-5 pb-4 border-b border-slate-200 dark:border-white/[0.06]">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0 space-y-2.5">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="inline-flex items-center gap-1.5 chip border-slate-200 bg-slate-50 text-slate-700 dark:border-white/10 dark:bg-white/[0.05] dark:text-slate-200">
                  <span className={`w-1.5 h-1.5 rounded-full ${stage.dot}`} />
                  {STAGE_LABELS[task.status] || task.status}
                </span>
                {roleConfig && (
                  <span className={`chip ${roleConfig.chip}`}>
                    <roleConfig.Icon className="w-3 h-3" />
                    {roleConfig.label}
                  </span>
                )}
                {riskConfig && (
                  <span className={`chip ${riskConfig.chip}`}>
                    <riskConfig.Icon className="w-3 h-3" />
                    {riskConfig.label} risk
                  </span>
                )}
                <span className="font-mono text-[11px] text-slate-400 dark:text-slate-500 ml-1">{task.task_id}</span>
              </div>
              <h2 className="text-lg font-semibold tracking-tight leading-snug text-slate-900 dark:text-white">
                {task.description}
              </h2>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="p-2 -mr-2 -mt-1 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 dark:hover:text-white dark:hover:bg-white/[0.07] transition shrink-0"
              aria-label="Close review drawer"
              title="Close (Esc)"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <dl className="mt-4 grid grid-cols-2 md:grid-cols-4 gap-x-6 gap-y-3">
            <Meta Icon={FileCode2} label="Target file">
              <span title={task.target_file}>{task.target_file || '—'}</span>
            </Meta>
            <Meta Icon={GitBranch} label="Branch">
              <span title={branch}>{branch}</span>
            </Meta>
            <Meta Icon={FolderGit2} label="Worktree">
              <span title={task.worktree_path}>{task.worktree_path || '—'}</span>
            </Meta>
            <Meta Icon={FlaskConical} label="Pytest">
              <span
                className={
                  task.pytest_status === 'passed'
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : task.pytest_status === 'failed'
                    ? 'text-rose-600 dark:text-rose-400'
                    : ''
                }
              >
                {task.pytest_status || 'pending'}
              </span>
              <span className="text-slate-400 dark:text-slate-500">
                {' '}
                · <RotateCw className="inline w-3 h-3 -mt-0.5" /> {task.retry_count ?? 0}/{task.max_retries ?? 3} retries
              </span>
            </Meta>
          </dl>
        </div>

        {/* Scrollable content */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {verdict?.notes && (
            <div className={`rounded-xl border p-4 flex gap-3 ${riskConfig ? riskConfig.callout : 'border-slate-200 bg-slate-50 dark:border-white/[0.07] dark:bg-white/[0.03]'}`}>
              <Bot className={`w-[18px] h-[18px] mt-0.5 shrink-0 ${riskConfig ? riskConfig.accent : 'text-slate-400'}`} />
              <div className="min-w-0">
                <h3 className="text-xs font-semibold text-slate-900 dark:text-white">
                  Reviewer agent verdict
                  {verdict.passed != null && (
                    <span className={`ml-2 font-medium ${verdict.passed ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                      {verdict.passed ? 'Audit passed' : 'Audit failed'}
                    </span>
                  )}
                </h3>
                <p className="mt-1 text-[13px] text-slate-700 dark:text-slate-300 leading-relaxed">{verdict.notes}</p>
              </div>
            </div>
          )}

          <div role="tablist" className="flex items-center gap-5 border-b border-slate-200 dark:border-white/[0.06]">
            {tabButton('diff', 'Changes')}
            {tabButton('reasoning', 'Reasoning', logs.length)}
          </div>

          {tab === 'diff' && (
            <div className="space-y-2.5 animate-fade-in">
              <div className="flex items-center justify-between gap-3 text-xs">
                <span className="font-mono text-slate-500 dark:text-slate-400 truncate">
                  {task.target_file || 'Worktree changes'}
                </span>
                {diffStats && (
                  <span className="font-mono tabular-nums shrink-0">
                    <span className="text-emerald-600 dark:text-emerald-400">+{diffStats.added}</span>{' '}
                    <span className="text-rose-600 dark:text-rose-400">−{diffStats.removed}</span>
                  </span>
                )}
              </div>
              <div className="rounded-xl overflow-hidden border border-slate-200 dark:border-white/[0.07] text-xs">
                {hasDiff ? (
                  <div className="overflow-x-auto">
                    <ReactDiffViewer
                      oldValue={parsed.oldCode}
                      newValue={parsed.newCode}
                      splitView={true}
                      useDarkTheme={theme === 'dark'}
                      compareMethod={DiffMethod.WORDS}
                      leftTitle="main (before)"
                      rightTitle={`${branch} (after)`}
                      styles={DIFF_STYLES}
                    />
                  </div>
                ) : (
                  <div className="px-6 py-12 flex flex-col items-center gap-2 text-center text-[13px] text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-ink-950/60">
                    <FileCode2 className="w-6 h-6 text-slate-300 dark:text-slate-600" />
                    No diff yet. It appears once the Coder agent writes to the worktree.
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === 'reasoning' && (
            <div className="animate-fade-in">
              {logs.length === 0 ? (
                <p className="py-10 text-center text-[13px] text-slate-500 dark:text-slate-400">
                  No reasoning traces logged for this task yet.
                </p>
              ) : (
                <ol className="relative ml-1.5 border-l border-slate-200 dark:border-white/[0.08] space-y-5 py-1">
                  {logs.map((log, i) => {
                    const style = agentStyle(log.agent_role);
                    return (
                      <li key={i} className="relative pl-6">
                        <span className={`absolute -left-[5px] top-1.5 w-[9px] h-[9px] rounded-full ring-4 ring-white dark:ring-ink-900 ${style.dot}`} />
                        <div className="flex flex-wrap items-center gap-2">
                          <span className={`chip ${style.chip}`}>{style.label}</span>
                          <span className="text-[11px] font-mono text-slate-400 dark:text-slate-500">
                            step {log.step_number ?? i + 1}
                            {log.timestamp ? ` · ${formatTime(log.timestamp)}` : ''}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[13.5px] text-slate-800 dark:text-slate-100 leading-relaxed">
                          {log.human_explanation}
                        </p>
                        {log.why_this_decision && (
                          <p className="mt-1 text-[13px] text-slate-500 dark:text-slate-400 leading-relaxed">
                            <span className="font-medium text-slate-600 dark:text-slate-300">Why:</span> {log.why_this_decision}
                          </p>
                        )}
                      </li>
                    );
                  })}
                </ol>
              )}
            </div>
          )}
        </div>

        {/* Governance footer */}
        <div className="px-6 py-3.5 border-t border-slate-200 dark:border-white/[0.06] bg-slate-50/80 dark:bg-ink-950/60 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md leading-relaxed">
            Nothing reaches <code className="font-mono text-slate-700 dark:text-slate-200">main</code> without you. A dry-run{' '}
            <code className="font-mono text-slate-700 dark:text-slate-200">git merge --no-commit --no-ff</code> checks for conflicts first.
          </p>
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              disabled={submitting !== null}
              onClick={handleReject}
              className="btn border-rose-200 bg-white text-rose-700 hover:bg-rose-50 dark:border-rose-400/25 dark:bg-rose-400/[0.06] dark:text-rose-300 dark:hover:bg-rose-400/15"
            >
              {submitting === 'reject' ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
              Reject &amp; clean worktree
            </button>
            <button
              type="button"
              disabled={submitting !== null}
              onClick={handleMerge}
              className="btn border-transparent text-white bg-gradient-to-b from-emerald-500 to-emerald-600 hover:from-emerald-400 hover:to-emerald-600 shadow-[inset_0_1px_0_rgba(255,255,255,0.2),0_6px_18px_-6px_rgba(16,185,129,0.7)]"
            >
              {submitting === 'merge' ? <Loader2 className="w-4 h-4 animate-spin" /> : <GitMerge className="w-4 h-4" />}
              Approve &amp; merge
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
