import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Maximize2, Minimize2, BrainCircuit, X } from 'lucide-react';
import { agentStyle, formatTime } from '../theme';

/**
 * Docked reasoning console. It is intentionally dark in both themes so it reads
 * as a terminal, and it publishes its height as --terminal-h so the page can
 * reserve exactly enough room underneath the board.
 */
export function TerminalOfThought({ tasks, selectedTask, isOpen, onToggle, onClearSelection }) {
  const [roleFilter, setRoleFilter] = useState('all');
  const [isTall, setIsTall] = useState(false);
  const rootRef = useRef(null);
  const bodyRef = useRef(null);

  const allEntries = useMemo(() => {
    const sourceTasks = selectedTask ? [selectedTask] : tasks;
    const flattened = [];
    for (const task of sourceTasks) {
      for (const log of task.thought_logs || []) {
        flattened.push({
          ...log,
          role: String(log.agent_role || 'coder').toLowerCase(),
          task_id: task.task_id,
          target_file: task.target_file,
        });
      }
    }
    return flattened;
  }, [tasks, selectedTask]);

  const roles = useMemo(() => Array.from(new Set(allEntries.map((e) => e.role))), [allEntries]);
  const activeRole = roleFilter !== 'all' && roles.includes(roleFilter) ? roleFilter : 'all';
  const entries = activeRole === 'all' ? allEntries : allEntries.filter((e) => e.role === activeRole);

  // Publish our height so <main> can pad itself and nothing hides behind the dock.
  useEffect(() => {
    const el = rootRef.current;
    if (!el) return undefined;
    const publish = () => document.documentElement.style.setProperty('--terminal-h', `${el.offsetHeight}px`);
    publish();
    const observer = new ResizeObserver(publish);
    observer.observe(el);
    return () => {
      observer.disconnect();
      document.documentElement.style.removeProperty('--terminal-h');
    };
  }, []);

  // When following one task, keep the newest trace in view.
  useEffect(() => {
    if (selectedTask && isOpen && bodyRef.current) {
      bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
    }
  }, [entries.length, selectedTask, isOpen]);

  return (
    <div
      ref={rootRef}
      className="fixed bottom-0 inset-x-0 z-30 border-t border-white/[0.08] bg-[#090b11]/95 backdrop-blur-xl text-slate-300 shadow-[0_-12px_40px_rgba(2,6,23,0.35)]"
    >
      {/* Title bar */}
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 h-11 flex items-center justify-between gap-3">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={isOpen}
          className="flex items-center gap-3 min-w-0 text-[13px] font-medium text-slate-200 hover:text-white transition rounded focus-visible:ring-offset-[#090b11]"
        >
          <span className="hidden sm:flex items-center gap-1.5" aria-hidden>
            <span className="w-2.5 h-2.5 rounded-full bg-[#ff5f57]" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#febc2e]" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#28c840]" />
          </span>
          <span className="font-mono truncate">terminal-of-thought</span>
          <span className="px-1.5 py-0.5 rounded text-[10.5px] font-mono tabular-nums bg-white/[0.07] text-slate-400">
            {entries.length} {entries.length === 1 ? 'trace' : 'traces'}
          </span>
        </button>

        <div className="flex items-center gap-1.5 min-w-0">
          {selectedTask ? (
            <span className="inline-flex items-center gap-1 pl-2 pr-1 h-6 rounded-md text-[11px] font-mono bg-indigo-400/15 text-indigo-200 border border-indigo-400/25 min-w-0">
              <span className="truncate">{selectedTask.task_id}</span>
              <button
                type="button"
                onClick={onClearSelection}
                aria-label="Show traces from all tasks"
                title="Show traces from all tasks"
                className="p-0.5 rounded hover:bg-white/10 shrink-0"
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ) : (
            <span className="hidden sm:inline text-[11px] font-mono text-slate-500">all tasks</span>
          )}

          {isOpen && roles.length > 1 && (
            <div className="hidden md:flex items-center gap-1 ml-1.5 pl-2.5 border-l border-white/[0.08]">
              {['all', ...roles].map((role) => {
                const active = activeRole === role;
                const style = role === 'all' ? null : agentStyle(role);
                return (
                  <button
                    key={role}
                    type="button"
                    onClick={() => setRoleFilter(role)}
                    aria-pressed={active}
                    className={`inline-flex items-center gap-1.5 px-2 h-6 rounded-md text-[11px] font-medium transition ${
                      active ? 'bg-white/[0.1] text-white' : 'text-slate-500 hover:text-slate-200 hover:bg-white/[0.05]'
                    }`}
                  >
                    {style && <span className={`w-1.5 h-1.5 rounded-full ${style.termRail}`} />}
                    {style ? style.label : 'All'}
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex items-center gap-0.5 ml-1.5 pl-2 border-l border-white/[0.08]">
            {isOpen && (
              <button
                type="button"
                onClick={() => setIsTall((v) => !v)}
                aria-label={isTall ? 'Shrink terminal' : 'Expand terminal'}
                title={isTall ? 'Shrink terminal' : 'Expand terminal'}
                className="p-1.5 rounded-md text-slate-500 hover:text-white hover:bg-white/[0.07] transition"
              >
                {isTall ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
              </button>
            )}
            <button
              type="button"
              onClick={onToggle}
              aria-label={isOpen ? 'Collapse terminal' : 'Open terminal'}
              title={isOpen ? 'Collapse terminal (T)' : 'Open terminal (T)'}
              className="p-1.5 rounded-md text-slate-500 hover:text-white hover:bg-white/[0.07] transition"
            >
              {isOpen ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>

      {/* Stream body */}
      {isOpen && (
        <div
          ref={bodyRef}
          className={`max-w-[1600px] mx-auto px-4 sm:px-6 pb-3 overflow-y-auto transition-[height] duration-200 ${
            isTall ? 'h-[55vh]' : 'h-52'
          }`}
        >
          {entries.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center gap-2 text-center text-[13px] text-slate-500">
              <BrainCircuit className="w-6 h-6 text-slate-600" />
              <span>No reasoning traces yet. Launch a task and each agent will explain its steps here.</span>
            </div>
          ) : (
            <ol className="font-mono text-xs">
              {entries.map((entry, idx) => {
                const style = agentStyle(entry.role);
                return (
                  <li
                    key={`${entry.task_id}-${entry.step_number}-${idx}`}
                    className="group relative grid grid-cols-[4.25rem_1fr] gap-x-3 py-2 pl-3 rounded-md hover:bg-white/[0.03]"
                  >
                    <span className={`absolute left-0 top-2.5 bottom-2.5 w-[2px] rounded-full ${style.termRail} opacity-70`} aria-hidden />
                    <time className="text-[11px] text-slate-600 tabular-nums pt-[3px]">{formatTime(entry.timestamp) || '--:--:--'}</time>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className={`px-1.5 py-[3px] rounded border text-[10px] font-semibold uppercase leading-none tracking-wide ${style.term}`}>
                          {style.label}
                        </span>
                        <span className="text-slate-300">{entry.task_id}</span>
                        {entry.step_number != null && <span className="text-slate-600">step {entry.step_number}</span>}
                        {entry.target_file && <span className="text-slate-500 truncate">{entry.target_file}</span>}
                      </div>
                      <p className="mt-1.5 font-sans text-[13px] leading-relaxed text-slate-200">{entry.human_explanation}</p>
                      {entry.why_this_decision && (
                        <p className="mt-0.5 font-sans text-[12.5px] leading-relaxed text-slate-500">
                          <span className="font-mono text-[11px] text-slate-600">why ›</span> {entry.why_this_decision}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
              <li className="grid grid-cols-[4.25rem_1fr] gap-x-3 py-2 pl-3 text-slate-600">
                <span />
                <span>
                  <span className="text-emerald-400/80">swarm@local</span>
                  <span className="text-slate-600"> ~ $ </span>
                  <span className="inline-block w-[7px] h-[14px] align-[-2px] bg-slate-400 animate-blink" />
                </span>
              </li>
            </ol>
          )}
        </div>
      )}
    </div>
  );
}
