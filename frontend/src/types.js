export const KANBAN_COLUMNS = [
  { id: 'queued', label: 'Queued', accent: 'border-slate-600', dot: 'bg-slate-400' },
  { id: 'coding', label: 'Coding', accent: 'border-sky-500/60', dot: 'bg-sky-400' },
  { id: 'testing', label: 'Testing', accent: 'border-amber-500/60', dot: 'bg-amber-400' },
  { id: 'review', label: 'Review', accent: 'border-violet-500/60', dot: 'bg-violet-400' },
  { id: 'ready_to_merge', label: 'Ready to Merge', accent: 'border-emerald-500/60', dot: 'bg-emerald-400' },
];

export const FALLBACK_COLUMN = {
  id: 'needs_human_help',
  label: 'Needs Human Help',
  accent: 'border-rose-500/70',
  dot: 'bg-rose-500',
};

/**
 * Normalize backend status strings (both Title Case from orchestrator.py
 * and snake_case from ast_db.py) into canonical column IDs.
 */
export function normalizeStatus(status) {
  if (!status) return 'queued';
  const s = String(status).trim().toLowerCase().replace(/[\s-]+/g, '_');
  if (s === 'generating_tests') return 'coding';
  if (['queued', 'coding', 'testing', 'review', 'ready_to_merge', 'needs_human_help'].includes(s)) {
    return s;
  }
  return 'queued';
}

/**
 * Convert a unified git diff string into { oldCode, newCode } for side-by-side rendering
 * when the API returns a single `git_diff` payload instead of separate file contents.
 */
export function parseUnifiedDiff(gitDiff) {
  if (!gitDiff || typeof gitDiff !== 'string') {
    return { oldCode: '', newCode: '' };
  }

  const oldLines = [];
  const newLines = [];
  const lines = gitDiff.split('\n');

  for (const line of lines) {
    if (
      line.startsWith('diff --git') ||
      line.startsWith('index ') ||
      line.startsWith('new file mode') ||
      line.startsWith('deleted file mode') ||
      line.startsWith('--- ') ||
      line.startsWith('+++ ') ||
      line.startsWith('@@ ')
    ) {
      continue;
    }
    if (line.startsWith('-')) {
      oldLines.push(line.slice(1));
    } else if (line.startsWith('+')) {
      newLines.push(line.slice(1));
    } else if (line.startsWith(' ')) {
      const content = line.slice(1);
      oldLines.push(content);
      newLines.push(content);
    } else if (line !== '\\ No newline at end of file') {
      oldLines.push(line);
      newLines.push(line);
    }
  }

  return {
    oldCode: oldLines.join('\n'),
    newCode: newLines.join('\n'),
  };
}
