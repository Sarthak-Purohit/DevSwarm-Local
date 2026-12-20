import React from 'react';

function ColumnSkeleton() {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white/60 p-3 dark:border-white/[0.06] dark:bg-white/[0.02]" aria-hidden>
      <div className="flex items-center gap-2 px-1">
        <div className="h-7 w-7 shrink-0 rounded-lg bg-slate-200/70 dark:bg-white/10" />
        <div className="flex-1 space-y-1.5">
          <div className="h-2.5 w-16 rounded bg-slate-200/70 dark:bg-white/10" />
          <div className="h-2 w-24 rounded bg-slate-200/50 dark:bg-white/[0.06]" />
        </div>
      </div>
      <div className="mt-3 space-y-2">
        {[0, 1].map((i) => (
          <div key={i} className="rounded-xl border border-slate-200/70 p-3 dark:border-white/[0.05]">
            <div className="h-2 w-3/4 rounded bg-slate-200/70 dark:bg-white/10" />
            <div className="mt-2 h-2 w-full rounded bg-slate-200/50 dark:bg-white/[0.06]" />
            <div className="mt-2 h-2 w-2/3 rounded bg-slate-200/50 dark:bg-white/[0.06]" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function BoardSkeleton() {
  return (
    <section className="panel p-4" aria-busy="true" aria-label="Loading swarm state">
      <div className="flex items-center gap-2 px-1 pb-3">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-indigo-400 opacity-60" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-indigo-500" />
        </span>
        <h2 className="text-[13px] font-semibold text-slate-900 dark:text-white">Loading swarm state…</h2>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <ColumnSkeleton key={i} />
        ))}
      </div>
    </section>
  );
}