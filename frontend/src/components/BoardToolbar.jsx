import React, { forwardRef } from 'react';
import { Search, X } from 'lucide-react';

const ROLE_OPTIONS = [
  { value: 'ALL', label: 'All' },
  { value: 'BACKEND_DATA', label: 'Backend' },
  { value: 'FRONTEND_UI', label: 'Frontend' },
];

export const BoardToolbar = forwardRef(function BoardToolbar(
  { query, onQueryChange, roleFilter, onRoleFilterChange, visibleCount, totalCount },
  searchRef
) {
  const isFiltered = visibleCount !== totalCount;

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
      <div className="flex items-baseline gap-2.5">
        <h2 className="text-[15px] font-semibold tracking-tight text-slate-900 dark:text-white">Pipeline</h2>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          {isFiltered ? `${visibleCount} of ${totalCount} tasks` : `${totalCount} ${totalCount === 1 ? 'task' : 'tasks'}`}
        </span>
      </div>

      <div className="flex items-center gap-2.5">
        <div
          role="group"
          aria-label="Filter by agent role"
          className="flex items-center p-0.5 h-9 rounded-lg border border-slate-200 bg-slate-100/80 dark:border-white/[0.08] dark:bg-white/[0.03]"
        >
          {ROLE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => onRoleFilterChange(opt.value)}
              aria-pressed={roleFilter === opt.value}
              className={`px-2.5 h-7 rounded-md text-xs font-medium transition ${
                roleFilter === opt.value
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-white/[0.12] dark:text-white'
                  : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <label className="relative flex items-center">
          <Search className="absolute left-2.5 w-4 h-4 text-slate-400 pointer-events-none" />
          <input
            ref={searchRef}
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') {
                onQueryChange('');
                e.currentTarget.blur();
              }
            }}
            placeholder="Search tasks, files, branches"
            aria-label="Search tasks"
            className="h-9 w-48 sm:w-64 rounded-lg pl-8 pr-8 text-[13px] border border-slate-200 bg-white text-slate-900 placeholder:text-slate-400 focus:border-indigo-400 focus:ring-2 focus:ring-indigo-500/20 focus:ring-offset-0 outline-none transition dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-indigo-400/60"
          />
          {query ? (
            <button
              type="button"
              onClick={() => onQueryChange('')}
              aria-label="Clear search"
              className="absolute right-2 p-0.5 rounded text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          ) : (
            <span className="kbd absolute right-2 pointer-events-none">/</span>
          )}
        </label>
      </div>
    </div>
  );
});
