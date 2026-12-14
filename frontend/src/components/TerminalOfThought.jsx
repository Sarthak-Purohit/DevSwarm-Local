import React, { useMemo, useState } from 'react';
import { ChevronDown, ChevronUp, Terminal, BrainCircuit } from 'lucide-react';

const ROLE_COLORS = {
  planner:
    'text-purple-700 dark:text-purple-300 bg-purple-50 dark:bg-purple-500/15 border-purple-200 dark:border-purple-500/30',
  test_writer:
    'text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-500/15 border-amber-200 dark:border-amber-500/30',
  coder:
    'text-sky-700 dark:text-sky-300 bg-sky-50 dark:bg-sky-500/15 border-sky-200 dark:border-sky-500/30',
  reviewer:
    'text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-500/15 border-emerald-200 dark:border-emerald-500/30',
};

export function TerminalOfThought({ tasks, selectedTask, isOpen, onToggle }) {
  const [showAllTasks, setShowAllTasks] = useState(false);

  const entries = useMemo(() => {
    const sourceTasks = !showAllTasks && selectedTask ? [selectedTask] : tasks;

    const flattened = [];
    for (const task of sourceTasks) {
      for (const log of task.thought_logs || []) {
        flattened.push({
          ...log,
          task_id: task.task_id,
          target_file: task.target_file,
        });
      }
    }
    return flattened;
  }, [tasks, selectedTask, showAllTasks]);

  return (
    <div className="fixed bottom-0 inset-x-0 z-30 border-t border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-slate-950/95 backdrop-blur-md shadow-[0_-8px_30px_rgba(15,23,42,0.08)] dark:shadow-2xl transition-colors duration-200">
      {/* Drawer Header Bar */}
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 h-11 flex items-center justify-between">
        <button
          type="button"
          onClick={onToggle}
          className="flex items-center gap-2 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:text-slate-950 dark:hover:text-white transition"
        >
          <Terminal className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
          <span>Terminal of Thought</span>
          <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
            {entries.length} traces
          </span>
          {isOpen ? (
            <ChevronDown className="w-4 h-4 text-slate-400" />
          ) : (
            <ChevronUp className="w-4 h-4 text-slate-400" />
          )}
        </button>

        <div className="flex items-center gap-2">
          {selectedTask && (
            <span className="hidden sm:inline text-[11px] font-mono text-slate-500 dark:text-slate-400">
              Focused:{' '}
              <span className="text-indigo-600 dark:text-indigo-300 font-medium">
                {selectedTask.task_id}
              </span>
            </span>
          )}
          <button
            type="button"
            onClick={() => setShowAllTasks((v) => !v)}
            className="px-2.5 py-1 rounded-md text-[11px] font-medium bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800 transition"
          >
            {showAllTasks || !selectedTask ? 'Showing All Tasks' : 'Filter: Selected Task'}
          </button>
        </div>
      </div>

      {/* Collapsible Stream Body */}
      {isOpen && (
        <div className="max-w-[1600px] mx-auto px-4 sm:px-6 pb-4 pt-1 max-h-64 overflow-y-auto space-y-2 font-mono text-xs">
          {entries.length === 0 ? (
            <div className="py-6 text-center text-slate-400 dark:text-slate-500 flex flex-col items-center gap-1.5">
              <BrainCircuit className="w-5 h-5 text-slate-400 dark:text-slate-600" />
              <span>
                No reasoning traces recorded yet. Submit a task or select a card to inspect agent thoughts.
              </span>
            </div>
          ) : (
            entries.map((entry, idx) => {
              const role = (entry.agent_role || 'coder').toLowerCase();
              const roleBadge = ROLE_COLORS[role] || ROLE_COLORS.coder;
              return (
                <div
                  key={`${entry.task_id}-${entry.step_number}-${idx}`}
                  className="rounded-lg bg-slate-50 dark:bg-slate-900/90 border border-slate-200/90 dark:border-slate-800/90 p-2.5 flex flex-col gap-1"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase border ${roleBadge}`}
                      >
                        {role}
                      </span>
                      <span className="text-indigo-600 dark:text-indigo-300 font-medium">
                        {entry.task_id}
                      </span>
                      {entry.step_number != null && (
                        <span className="text-slate-400 dark:text-slate-500">
                          step #{entry.step_number}
                        </span>
                      )}
                      {entry.target_file && (
                        <span className="text-slate-500 dark:text-slate-400">
                          ({entry.target_file})
                        </span>
                      )}
                    </div>
                    {entry.timestamp && (
                      <span className="text-[10px] text-slate-400 dark:text-slate-500">
                        {entry.timestamp}
                      </span>
                    )}
                  </div>
                  <p className="text-slate-800 dark:text-slate-200 font-sans text-xs leading-relaxed">
                    <span className="text-slate-500 dark:text-slate-400 font-medium">What: </span>
                    {entry.human_explanation}
                  </p>
                  {entry.why_this_decision && (
                    <p className="text-slate-600 dark:text-slate-400 font-sans text-xs leading-relaxed">
                      <span className="text-slate-500 font-medium">Why: </span>
                      {entry.why_this_decision}
                    </p>
                  )}
                </div>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
