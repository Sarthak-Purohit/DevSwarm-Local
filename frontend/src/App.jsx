import React, { useEffect, useState } from 'react';
import { AlertCircle, X } from 'lucide-react';
import { useTaskPolling } from './hooks/useTaskPolling';
import { Header } from './components/Header';
import { KanbanBoard } from './components/KanbanBoard';
import { TerminalOfThought } from './components/TerminalOfThought';
import { ReviewDrawer } from './components/ReviewDrawer';
import { NewTaskModal } from './components/NewTaskModal';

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
      return localStorage.getItem('devswarm-theme') || 'light';
    }
    return 'light';
  });

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('devswarm-theme', theme);
  }, [theme]);

  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [isReviewOpen, setIsReviewOpen] = useState(false);
  const [isTerminalOpen, setIsTerminalOpen] = useState(true);
  const [isNewTaskOpen, setIsNewTaskOpen] = useState(false);

  const selectedTask = tasks.find((t) => t.task_id === selectedTaskId) || null;

  const handleSelectTask = (task) => {
    setSelectedTaskId(task.task_id);
    setIsReviewOpen(true);
  };

  const handleToggleMode = () => {
    setMode((prev) => (prev === 'live' ? 'demo' : 'live'));
  };

  const handleToggleTheme = () => {
    setTheme((prev) => (prev === 'light' ? 'dark' : 'light'));
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-white to-indigo-50/40 dark:from-slate-950 dark:via-slate-950 dark:to-indigo-950/20 text-slate-900 dark:text-slate-100 flex flex-col pb-72 transition-colors duration-200">
      <Header
        theme={theme}
        onToggleTheme={handleToggleTheme}
        connectionStatus={connectionStatus}
        mode={mode}
        onToggleMode={handleToggleMode}
        onOpenNewTask={() => setIsNewTaskOpen(true)}
        isTerminalOpen={isTerminalOpen}
        onToggleTerminal={() => setIsTerminalOpen((v) => !v)}
        lastUpdated={lastUpdated}
      />

      <main className="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 py-6 space-y-5">
        {mode === 'live' && connectionStatus === 'offline' && (
          <div className="rounded-xl bg-amber-50 dark:bg-amber-500/10 border border-amber-200 dark:border-amber-500/30 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs text-amber-900 dark:text-amber-200 shadow-sm">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />
              <span>
                FastAPI Control Plane (<code className="font-mono font-semibold text-amber-950 dark:text-amber-100">GET /api/tasks</code>) is not reachable on{' '}
                <code className="font-mono font-semibold text-amber-950 dark:text-amber-100">localhost:8000</code>. Start{' '}
                <code className="font-mono font-semibold text-amber-950 dark:text-amber-100">uvicorn backend.main:app --reload</code> or switch to Demo Mode to preview the UI.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setMode('demo')}
              className="px-3 py-1.5 rounded-lg font-semibold bg-amber-100 hover:bg-amber-200 dark:bg-amber-500/20 dark:hover:bg-amber-500/30 text-amber-900 dark:text-amber-100 border border-amber-300 dark:border-amber-400/40 transition"
            >
              Load Demo Data
            </button>
          </div>
        )}

        {actionError && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-500/15 border border-rose-200 dark:border-rose-500/40 px-4 py-3 flex items-center justify-between gap-3 text-xs text-rose-800 dark:text-rose-200 shadow-sm">
            <span>{actionError}</span>
            <button
              type="button"
              onClick={() => setActionError(null)}
              className="p-1 rounded hover:bg-rose-100 dark:hover:bg-rose-500/20"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        <KanbanBoard
          tasks={tasks}
          selectedTaskId={selectedTaskId}
          onSelectTask={handleSelectTask}
        />
      </main>

      <TerminalOfThought
        tasks={tasks}
        selectedTask={selectedTask}
        isOpen={isTerminalOpen}
        onToggle={() => setIsTerminalOpen((v) => !v)}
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
