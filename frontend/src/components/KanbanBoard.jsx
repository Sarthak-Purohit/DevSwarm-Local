import React from 'react';
import { CheckCircle2 } from 'lucide-react';
import { FALLBACK_COLUMN, KANBAN_COLUMNS } from '../types';
import { STAGE_STYLES } from '../theme';
import { TaskCard } from './TaskCard';

function Column({ col, tasks, selectedTaskId, onSelectTask, isFiltered }) {
  const stage = STAGE_STYLES[col.id];
  const { Icon } = stage;

  return (
    <section className="panel relative flex flex-col min-h-[15rem] overflow-hidden">
      {/* Soft stage-coloured glow at the top of the column */}
      <div
        className={`pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b ${stage.glow} to-transparent opacity-40 dark:opacity-30`}
        aria-hidden
      />

      <header className="relative px-3.5 pt-3.5 pb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className={`h-7 w-7 rounded-lg flex items-center justify-center shrink-0 ${stage.iconWrap}`}>
            <Icon className="w-4 h-4" />
          </span>
          <div className="min-w-0">
            <h3 className="text-[13px] font-semibold text-slate-900 dark:text-white leading-tight truncate">{col.label}</h3>
            <p className="text-[10.5px] text-slate-500 dark:text-slate-500 truncate">{stage.hint}</p>
          </div>
        </div>
        <span className="min-w-[22px] h-[22px] px-1.5 inline-flex items-center justify-center rounded-md text-[11px] font-mono font-medium tabular-nums bg-slate-100 text-slate-600 dark:bg-white/[0.06] dark:text-slate-300">
          {tasks.length}
        </span>
      </header>

      <div className="relative px-2.5 pb-2.5 space-y-2.5 flex-1 overflow-y-auto max-h-[34rem]">
        {tasks.length === 0 ? (
          <div className="h-full min-h-[8.5rem] rounded-xl border border-dashed border-slate-200 dark:border-white/[0.07] flex flex-col items-center justify-center gap-1.5 text-center px-4">
            <Icon className="w-5 h-5 text-slate-300 dark:text-slate-600" />
            <span className="text-xs text-slate-400 dark:text-slate-500">
              {isFiltered ? 'No matching tasks' : `Nothing ${col.id === 'queued' ? 'queued' : `in ${col.label.toLowerCase()}`}`}
            </span>
          </div>
        ) : (
          tasks.map((task) => (
            <TaskCard key={task.task_id} task={task} isSelected={selectedTaskId === task.task_id} onSelect={onSelectTask} />
          ))
        )}
      </div>
    </section>
  );
}

export function KanbanBoard({ tasks, selectedTaskId, onSelectTask, isFiltered = false }) {
  const tasksFor = (colId) => tasks.filter((t) => t.status === colId);
  const helpTasks = tasksFor(FALLBACK_COLUMN.id);
  const helpStage = STAGE_STYLES[FALLBACK_COLUMN.id];

  return (
    <div className="space-y-4">
      {/* 5-column primary Kanban grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5">
        {KANBAN_COLUMNS.map((col) => (
          <Column
            key={col.id}
            col={col}
            tasks={tasksFor(col.id)}
            selectedTaskId={selectedTaskId}
            onSelectTask={onSelectTask}
            isFiltered={isFiltered}
          />
        ))}
      </div>

      {/* Needs Human Help fallback lane */}
      {helpTasks.length === 0 ? (
        <section className="panel px-4 py-3 flex items-center gap-2.5 text-[13px] text-slate-500 dark:text-slate-400">
          <CheckCircle2 className="w-4 h-4 text-emerald-500 dark:text-emerald-400 shrink-0" />
          <span>
            <span className="font-medium text-slate-700 dark:text-slate-200">No escalations.</span>{' '}
            Tasks that exhaust the 3-retry self-healing loop land here with their failing diff.
          </span>
        </section>
      ) : (
        <section className="relative rounded-2xl border border-rose-200 bg-rose-50/60 dark:border-rose-400/20 dark:bg-rose-500/[0.04] p-3.5 overflow-hidden">
          <div
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(40rem_12rem_at_0%_0%,rgba(244,63,94,0.12),transparent_70%)]"
            aria-hidden
          />
          <header className="relative flex items-center justify-between gap-3 mb-3 px-0.5">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className={`h-7 w-7 rounded-lg flex items-center justify-center shrink-0 ${helpStage.iconWrap}`}>
                <helpStage.Icon className="w-4 h-4" />
              </span>
              <div className="min-w-0">
                <h3 className="text-[13px] font-semibold text-rose-900 dark:text-rose-100 leading-tight">
                  {FALLBACK_COLUMN.label}
                </h3>
                <p className="text-[10.5px] text-rose-700/80 dark:text-rose-200/60 truncate">
                  Agents hit the 3-retry self-healing ceiling — review the failing diff and decide.
                </p>
              </div>
            </div>
            <span className="min-w-[22px] h-[22px] px-1.5 inline-flex items-center justify-center rounded-md text-[11px] font-mono font-medium tabular-nums bg-rose-100 text-rose-700 dark:bg-rose-400/15 dark:text-rose-200">
              {helpTasks.length}
            </span>
          </header>

          <div className="relative grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-3.5">
            {helpTasks.map((task) => (
              <TaskCard key={task.task_id} task={task} isSelected={selectedTaskId === task.task_id} onSelect={onSelectTask} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
