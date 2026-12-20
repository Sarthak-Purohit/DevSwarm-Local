import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AlertCircle, X } from 'lucide-react';
import { useTaskPolling } from './hooks/useTaskPolling';
import { Header } from './components/Header';
import { StatsBar } from './components/StatsBar';
import { BoardToolbar } from './components/BoardToolbar';
import { KanbanBoard } from './components/KanbanBoard';
import { TerminalOfThought } from './components/TerminalOfThought';
import { ReviewDrawer } from './components/ReviewDrawer';
import { NewTaskModal } from './components/NewTaskModal';
import { EmptyState } from './components/EmptyState';
import { BoardSkeleton } from './components/BoardSkeleton';

function isTypingTarget(el) {
  if (!el) return false;
  const tag = el.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable;
}

export default function App() {
  const {
    mode,
    setMode,
    tasks,
    connectionStatus,
    lastUpdated,
    actionError,
    setActionError,
    createTask,
    mergeTask,
    rejectTask,
  } = useTaskPolling();

  const [theme, setTheme] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('devswarm-theme') || 'dark';
    }
    return 'dark';
  });

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('devswarm-theme', theme);
  }, [theme]);

  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [isReviewOpen, setIsReviewOpen] = useState(false);
  // Keep the reasoning console out of the way on phones, where it would cover the board.
  const [isTerminalOpen, setIsTerminalOpen] = useState(() => {
    if (typeof window === 'undefined') return true;
    return !window.matchMedia('(max-width: 640px)').matches;
  });
  const [isNewTaskOpen, setIsNewTaskOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [roleFilter, setRoleFilter] = useState('ALL');
  const searchRef = useRef(null);

  const selectedTask = tasks.find((t) => t.task_id === selectedTaskId) || null;
  const isInitialLoad = mode === 'live' && connectionStatus === 'connecting' && tasks.length === 0;

  const visibleTasks = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tasks.filter((t) => {
      if (roleFilter !== 'ALL' && t.role !== roleFilter) return false;
      if (!q) return true;
      return [t.task_id, t.description, t.target_file, t.branch_name]
        .filter(Boolean)
        .some((field) => String(field).toLowerCase().includes(q));
    });
  }, [tasks, query, roleFilter]);

  const handleSelectTask = (task) => {
    setSelectedTaskId(task.task_id);
    setIsReviewOpen(true);
  };

  // Global keyboard shortcuts: N = new task, T = toggle terminal, / = search.
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey || isTypingTarget(e.target)) return;
      if (isNewTaskOpen || isReviewOpen) return;
      const key = e.key.toLowerCase();
      if (key === 'n') {
        e.preventDefault();
        setIsNewTaskOpen(true);
      } else if (key === 't') {
        e.preventDefault();
        setIsTerminalOpen((v) => !v);
      } else if (key === '/') {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isNewTaskOpen, isReviewOpen]);

  return (
    <div className="app-backdrop min-h-screen flex flex-col text-slate-900 dark:text-slate-100">
      <Header
        theme={theme}
        onToggleTheme={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
        connectionStatus={connectionStatus}
        mode={mode}
        onSetMode={setMode}
        onOpenNewTask={() => setIsNewTaskOpen(true)}
        isTerminalOpen={isTerminalOpen}
        onToggleTerminal={() => setIsTerminalOpen((v) => !v)}
        lastUpdated={lastUpdated}
      />

      {/* Bottom padding tracks the real height of the docked terminal so it never covers content. */}
      <main
        className="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 pt-6 space-y-5"
        style={{ paddingBottom: 'calc(var(--terminal-h, 3rem) + 1.75rem)' }}
      >
        {mode === 'live' && connectionStatus === 'offline' && (
          <div className="animate-rise-in rounded-xl border border-amber-200 bg-amber-50 dark:border-amber-400/20 dark:bg-amber-400/[0.07] px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-[13px] text-amber-900 dark:text-amber-100">
            <div className="flex items-start gap-2.5 min-w-0">
              <AlertCircle className="w-4 h-4 mt-0.5 text-amber-600 dark:text-amber-300 shrink-0" />
              <span className="leading-relaxed">
                The FastAPI control plane isn&apos;t reachable on{' '}
                <code className="font-mono text-xs font-semibold">localhost:8000</code>. Start it with{' '}
                <code className="font-mono text-xs font-semibold px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-400/10">
                  uvicorn backend.main:app --reload
                </code>{' '}
                or preview the UI with demo data.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setMode('demo')}
              className="btn h-8 border-amber-300 bg-amber-100 hover:bg-amber-200 text-amber-900 dark:border-amber-400/30 dark:bg-amber-400/15 dark:hover:bg-amber-400/25 dark:text-amber-100"
            >
              Load demo data
            </button>
          </div>
        )}

        {actionError && (
          <div className="animate-rise-in rounded-xl border border-rose-200 bg-rose-50 dark:border-rose-400/25 dark:bg-rose-400/[0.08] px-4 py-3 flex items-center justify-between gap-3 text-[13px] text-rose-800 dark:text-rose-100">
            <span className="flex items-center gap-2.5 min-w-0">
              <AlertCircle className="w-4 h-4 text-rose-500 dark:text-rose-300 shrink-0" />
              <span className="truncate">{actionError}</span>
            </span>
            <button
              type="button"
              onClick={() => setActionError(null)}
              aria-label="Dismiss error"
              className="p-1 rounded-md hover:bg-rose-100 dark:hover:bg-rose-400/15 transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        <StatsBar tasks={tasks} />

        {tasks.length === 0 ? (
          isInitialLoad ? (
            <BoardSkeleton />
          ) : (
            <EmptyState onNewTask={() => setIsNewTaskOpen(true)} />
          )
        ) : (
          <>
            <BoardToolbar
              ref={searchRef}
              query={query}
              onQueryChange={setQuery}
              roleFilter={roleFilter}
              onRoleFilterChange={setRoleFilter}
              visibleCount={visibleTasks.length}
              totalCount={tasks.length}
            />

            <KanbanBoard
              tasks={visibleTasks}
              selectedTaskId={selectedTaskId}
              onSelectTask={handleSelectTask}
              isFiltered={visibleTasks.length !== tasks.length}
            />
          </>
        )}
      </main>

      <TerminalOfThought
        tasks={tasks}
        selectedTask={selectedTask}
        isOpen={isTerminalOpen}
        onToggle={() => setIsTerminalOpen((v) => !v)}
        onClearSelection={() => setSelectedTaskId(null)}
      />

      {isReviewOpen && selectedTask && (
        <ReviewDrawer
          task={selectedTask}
          theme={theme}
          onClose={() => setIsReviewOpen(false)}
          onMerge={mergeTask}
          onReject={rejectTask}
        />
      )}

      <NewTaskModal
        isOpen={isNewTaskOpen}
        onClose={() => setIsNewTaskOpen(false)}
        onSubmit={createTask}
      />
    </div>
  );
}
