import React from 'react';
import { Layers, Bot, GitPullRequestArrow, LifeBuoy, FlaskConical } from 'lucide-react';
import { FALLBACK_COLUMN, KANBAN_COLUMNS } from '../types';
import { STAGE_STYLES } from '../theme';

const ALL_STAGES = [...KANBAN_COLUMNS, FALLBACK_COLUMN];

function Stat({ Icon, label, value, sub, tone }) {
  return (
    <div className="flex items-center gap-3 px-4 py-3.5 min-w-0">
      <div className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${tone}`}>
        <Icon className="w-[18px] h-[18px]" />
      </div>
      <div className="min-w-0">
        <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400 truncate">{label}</div>
        <div className="flex items-baseline gap-1.5">
          <span className="text-xl font-semibold tabular-nums tracking-tight text-slate-900 dark:text-white leading-tight">
            {value}
          </span>
          {sub && <span className="text-[11px] text-slate-400 dark:text-slate-500 truncate">{sub}</span>}
        </div>
      </div>
    </div>
  );
}

export function StatsBar({ tasks }) {
  const count = (id) => tasks.filter((t) => t.status === id).length;
  const total = tasks.length;
  const active = count('coding') + count('testing');
  const awaiting = count('review') + count('ready_to_merge');
  const escalated = count('needs_human_help');
  const passed = tasks.filter((t) => t.pytest_status === 'passed').length;
  const failed = tasks.filter((t) => t.pytest_status === 'failed').length;
  const passRate = passed + failed > 0 ? `${Math.round((passed / (passed + failed)) * 100)}%` : '—';

  return (
    <section className="panel overflow-hidden" aria-label="Swarm overview">
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 divide-x divide-y xl:divide-y-0 divide-slate-200/70 dark:divide-white/[0.05] [&>*:first-child]:border-t-0">
        <Stat
          Icon={Layers}
          label="Total tasks"
          value={total}
          sub="in pipeline"
          tone="bg-indigo-50 text-indigo-600 dark:bg-indigo-400/10 dark:text-indigo-300"
        />
        <Stat
          Icon={Bot}
          label="Agents working"
          value={active}
          sub="coding + testing"
          tone="bg-sky-50 text-sky-600 dark:bg-sky-400/10 dark:text-sky-300"
        />
        <Stat
          Icon={GitPullRequestArrow}
          label="Awaiting you"
          value={awaiting}
          sub="review + merge"
          tone="bg-emerald-50 text-emerald-600 dark:bg-emerald-400/10 dark:text-emerald-300"
        />
        <Stat
          Icon={LifeBuoy}
          label="Escalated"
          value={escalated}
          sub="needs human help"
          tone={
            escalated > 0
              ? 'bg-rose-50 text-rose-600 dark:bg-rose-400/10 dark:text-rose-300'
              : 'bg-slate-100 text-slate-500 dark:bg-white/[0.05] dark:text-slate-400'
          }
        />
        <Stat
          Icon={FlaskConical}
          label="Pytest pass rate"
          value={passRate}
          sub={passed + failed > 0 ? `${passed} of ${passed + failed} runs` : 'no finished runs'}
          tone="bg-amber-50 text-amber-600 dark:bg-amber-400/10 dark:text-amber-300"
        />
      </div>

      {/* Pipeline distribution */}
      <div className="px-4 py-3 border-t border-slate-200/70 dark:border-white/[0.05] flex flex-col lg:flex-row lg:items-center gap-x-5 gap-y-2.5">
        <div className="flex h-1.5 flex-1 gap-0.5 rounded-full overflow-hidden bg-slate-100 dark:bg-white/[0.05]">
          {total > 0 &&
            ALL_STAGES.map((stage) => {
              const n = count(stage.id);
              if (n === 0) return null;
              return (
                <div
                  key={stage.id}
                  className={`${STAGE_STYLES[stage.id].bar} transition-all duration-500`}
                  style={{ width: `${(n / total) * 100}%` }}
                  title={`${stage.label}: ${n}`}
                />
              );
            })}
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {ALL_STAGES.map((stage) => (
            <span key={stage.id} className="inline-flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
              <span className={`w-1.5 h-1.5 rounded-full ${STAGE_STYLES[stage.id].dot}`} />
              {stage.label}
              <span className="font-mono tabular-nums text-slate-700 dark:text-slate-200">{count(stage.id)}</span>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
