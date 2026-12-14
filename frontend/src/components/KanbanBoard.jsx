import React from 'react';
import { AlertOctagon } from 'lucide-react';
import { FALLBACK_COLUMN, KANBAN_COLUMNS } from '../types';
import { TaskCard } from './TaskCard';

export function KanbanBoard({ tasks, selectedTaskId, onSelectTask }) {
  const getTasksForColumn = (colId) => tasks.filter((t) => t.status === colId);
  const helpTasks = getTasksForColumn(FALLBACK_COLUMN.id);

  return (
    <div className="space-y-5">
      {/* 5-Column Primary Kanban Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-4">
        {KANBAN_COLUMNS.map((col) => {
          const colTasks = getTasksForColumn(col.id);
          return (
            <section
              key={col.id}
              className={`rounded-2xl bg-slate-100/75 dark:bg-slate-900/45 border border-slate-200/90 dark:border-slate-800/90 border-t-[3px] ${col.accent} flex flex-col min-h-[360px] shadow-sm shadow-slate-200/50 dark:shadow-none transition-colors duration-200`}
            >
              <div className="px-4 py-3 border-b border-slate-200/80 dark:border-slate-800/80 flex items-center justify-between bg-white/50 dark:bg-transparent rounded-t-xl">
                <div className="flex items-center gap-2">
                  <span className={`w-2 h-2 rounded-full ${col.dot}`} />
                  <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                    {col.label}
                  </h2>
                </div>
                <span className="px-2 py-0.5 rounded-full text-[11px] font-mono font-medium bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700/60">
                  {colTasks.length}
                </span>
              </div>

              <div className="p-3 space-y-3 flex-1 overflow-y-auto max-h-[520px]">
                {colTasks.length === 0 ? (
                  <div className="h-28 rounded-xl border border-dashed border-slate-300/80 dark:border-slate-800 flex items-center justify-center text-xs text-slate-400 dark:text-slate-500">
                    No tasks in {col.label}
                  </div>
                ) : (
                  colTasks.map((task) => (
                    <TaskCard
                      key={task.task_id}
                      task={task}
                      isSelected={selectedTaskId === task.task_id}
                      onSelect={onSelectTask}
                    />
                  ))
                )}
              </div>
            </section>
          );
        })}
      </div>

      {/* Needs Human Help Fallback Lane */}
      <section className="rounded-2xl bg-rose-50/75 dark:bg-rose-950/15 border border-rose-200 dark:border-rose-500/30 p-4 shadow-sm shadow-rose-100/50 dark:shadow-none transition-colors duration-200">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <AlertOctagon className="w-4 h-4 text-rose-600 dark:text-rose-400" />
            <h2 className="text-xs font-semibold uppercase tracking-wider text-rose-800 dark:text-rose-200">
              {FALLBACK_COLUMN.label} (3-Retry Self-Healing Escalation)
            </h2>
          </div>
          <span className="px-2 py-0.5 rounded-full text-[11px] font-mono font-medium bg-rose-100 dark:bg-rose-500/20 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-500/30">
            {helpTasks.length}
          </span>
        </div>

        {helpTasks.length === 0 ? (
          <p className="text-xs text-slate-500 dark:text-slate-400">
            No escalated tasks. Tasks that exhaust the 3-retry native pytest self-healing loop appear here with failing diffs and tracebacks.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {helpTasks.map((task) => (
              <TaskCard
                key={task.task_id}
                task={task}
                isSelected={selectedTaskId === task.task_id}
                onSelect={onSelectTask}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
