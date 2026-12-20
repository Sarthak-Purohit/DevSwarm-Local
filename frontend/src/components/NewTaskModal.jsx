import React, { useEffect, useRef, useState } from 'react';
import { X, Sparkles, Loader2, CornerDownLeft } from 'lucide-react';

const EXAMPLES = [
  'Add a slugify() helper in backend/utils/string_helpers.py and verify with pytest.',
  'Add a clamp(value, low, high) function to backend/utils/math_helpers.py with tests.',
  'Expose GET /api/telemetry returning AST token-savings metrics.',
];

export function NewTaskModal({ isOpen, onClose, onSubmit }) {
  const [prompt, setPrompt] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const textareaRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return undefined;
    textareaRef.current?.focus();
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const submit = async () => {
    const trimmed = prompt.trim();
    if (!trimmed || submitting) return;
    setSubmitting(true);
    const ok = await onSubmit(trimmed);
    setSubmitting(false);
    if (ok) {
      setPrompt('');
      onClose();
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    submit();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center p-4 pt-24 sm:pt-4" role="dialog" aria-modal="true" aria-labelledby="new-task-title">
      <div className="absolute inset-0 bg-slate-900/40 dark:bg-black/60 backdrop-blur-[3px] animate-fade-in" onClick={onClose} aria-hidden />

      <div className="relative w-full max-w-xl rounded-2xl bg-white dark:bg-ink-850 border border-slate-200 dark:border-white/[0.09] shadow-2xl overflow-hidden animate-pop-in">
        <div className="px-5 pt-5 pb-1 flex items-start justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="h-9 w-9 rounded-xl flex items-center justify-center bg-indigo-50 text-indigo-600 dark:bg-indigo-400/10 dark:text-indigo-300">
              <Sparkles className="w-[18px] h-[18px]" />
            </span>
            <div>
              <h2 id="new-task-title" className="text-[15px] font-semibold tracking-tight text-slate-900 dark:text-white">
                New swarm task
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Describe a feature or bug fix in plain English.</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="p-1.5 -mr-1 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 dark:hover:text-white dark:hover:bg-white/[0.07] transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div>
            <label htmlFor="task-prompt" className="sr-only">
              Natural-language request
            </label>
            <textarea
              id="task-prompt"
              ref={textareaRef}
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
                  e.preventDefault();
                  submit();
                }
              }}
              placeholder="e.g. Add a slugify() helper in backend/utils/string_helpers.py and verify with pytest."
              className="w-full rounded-xl px-3.5 py-3 text-sm leading-relaxed resize-none outline-none transition border border-slate-200 bg-slate-50 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/20 focus:ring-offset-0 dark:border-white/[0.08] dark:bg-black/25 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:bg-black/30 dark:focus:border-indigo-400/60"
              required
            />
            <p className="mt-2 text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              The Planner agent scans the repository&apos;s AST skeleton and splits your request into subtasks, each in its own Git worktree.
            </p>
          </div>

          <div>
            <div className="section-label mb-2">Try an example</div>
            <div className="flex flex-col gap-1.5">
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => {
                    setPrompt(example);
                    textareaRef.current?.focus();
                  }}
                  className="text-left text-xs px-3 py-2 rounded-lg border border-slate-200 text-slate-600 hover:border-indigo-300 hover:bg-indigo-50/60 hover:text-slate-900 transition dark:border-white/[0.07] dark:text-slate-400 dark:hover:border-indigo-400/40 dark:hover:bg-indigo-400/[0.06] dark:hover:text-slate-100"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 pt-1">
            <span className="hidden sm:inline-flex items-center gap-1.5 text-[11px] text-slate-400 dark:text-slate-500">
              <span className="kbd">Ctrl</span>
              <span className="kbd">
                <CornerDownLeft className="w-2.5 h-2.5" />
              </span>
              to launch
            </span>
            <div className="flex items-center gap-2 ml-auto">
              <button type="button" onClick={onClose} className="btn-ghost">
                Cancel
              </button>
              <button type="submit" disabled={submitting || !prompt.trim()} className="btn-primary">
                {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                Launch task
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
