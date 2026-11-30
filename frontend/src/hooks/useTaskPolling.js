import { useCallback, useEffect, useRef, useState } from 'react';
import { MOCK_TASKS, MOCK_TELEMETRY } from '../mockData';
import { normalizeStatus } from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

export function useTaskPolling() {
  const [mode, setMode] = useState('live'); // 'live' | 'demo'
  const [tasks, setTasks] = useState([]);
  const [telemetry, setTelemetry] = useState(MOCK_TELEMETRY);
  const [connectionStatus, setConnectionStatus] = useState('connecting'); // 'connected' | 'offline' | 'demo'
  const [lastUpdated, setLastUpdated] = useState(null);
  const [actionError, setActionError] = useState(null);

  const demoTasksRef = useRef(MOCK_TASKS);

  const fetchTasks = useCallback(async () => {
    if (mode === 'demo') {
      setTasks(demoTasksRef.current);
      setTelemetry(MOCK_TELEMETRY);
      setConnectionStatus('demo');
      setLastUpdated(new Date().toLocaleTimeString());
      return;
    }

    try {
      const res = await fetch(`${API_BASE}/api/tasks`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      const rawTasks = Array.isArray(data) ? data : data.tasks || [];
      const normalized = rawTasks.map((t) => ({
        ...t,
        task_id: t.task_id || t.id,
        status: normalizeStatus(t.status),
        thought_logs: t.thought_logs || [],
      }));

      setTasks(normalized);
      if (!Array.isArray(data) && data.telemetry) {
        setTelemetry((prev) => ({ ...prev, ...data.telemetry }));
      }
      setConnectionStatus('connected');
      setLastUpdated(new Date().toLocaleTimeString());
    } catch {
      setConnectionStatus('offline');
    }
  }, [mode]);

  useEffect(() => {
    fetchTasks();
    const intervalId = setInterval(fetchTasks, 1000);
    return () => clearInterval(intervalId);
  }, [fetchTasks]);

  const createTask = useCallback(
    async (prompt) => {
      setActionError(null);
      if (mode === 'demo') {
        const id = `task-${Math.random().toString(36).slice(2, 6)}`;
        const newTask = {
          task_id: id,
          role: prompt.toLowerCase().includes('react') || prompt.toLowerCase().includes('ui')
            ? 'FRONTEND_UI'
            : 'BACKEND_DATA',
          description: prompt,
          target_file: prompt.toLowerCase().includes('react')
            ? `frontend/src/components/${id}.jsx`
            : `backend/utils/${id}.py`,
          status: 'queued',
          branch_name: `swarm/${id}`,
          worktree_path: `worktrees/${id}`,
          retry_count: 0,
          max_retries: 3,
          pytest_status: 'pending',
          risk_score: null,
          thought_logs: [
            {
              agent_role: 'planner',
              step_number: 1,
              human_explanation: 'Decomposed prompt using AST skeleton (<4,096 tokens) and provisioned isolated Git worktree.',
              why_this_decision: 'Ensures zero file collisions with concurrent tasks.',
              timestamp: new Date().toLocaleTimeString(),
            },
          ],
        };
        demoTasksRef.current = [newTask, ...demoTasksRef.current];
        setTasks(demoTasksRef.current);
        return true;
      }

      try {
        const res = await fetch(`${API_BASE}/api/tasks`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt, description: prompt }),
        });
        if (!res.ok) throw new Error(`Failed to create task (HTTP ${res.status})`);
        await fetchTasks();
        return true;
      } catch (err) {
        setActionError(err.message || 'Could not reach FastAPI server.');
        return false;
      }
    },
    [mode, fetchTasks]
  );

  const mergeTask = useCallback(
    async (taskId) => {
      setActionError(null);
      if (mode === 'demo') {
        demoTasksRef.current = demoTasksRef.current.filter((t) => t.task_id !== taskId);
        setTasks(demoTasksRef.current);
        return true;
      }

      try {
        const res = await fetch(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}/merge`, {
          method: 'POST',
        });
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.detail || `Merge failed (HTTP ${res.status})`);
        }
        await fetchTasks();
        return true;
      } catch (err) {
        setActionError(err.message || 'Merge failed.');
        return false;
      }
    },
    [mode, fetchTasks]
  );

  const rejectTask = useCallback(
    async (taskId) => {
      setActionError(null);
      if (mode === 'demo') {
        demoTasksRef.current = demoTasksRef.current.filter((t) => t.task_id !== taskId);
        setTasks(demoTasksRef.current);
        return true;
      }

      try {
        const res = await fetch(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}/reject`, {
          method: 'POST',
        });
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.detail || `Reject failed (HTTP ${res.status})`);
        }
        await fetchTasks();
        return true;
      } catch (err) {
        setActionError(err.message || 'Reject failed.');
        return false;
      }
    },
    [mode, fetchTasks]
  );

  return {
    mode,
    setMode,
    tasks,
    telemetry,
    connectionStatus,
    lastUpdated,
    actionError,
    setActionError,
    createTask,
    mergeTask,
    rejectTask,
  };
}
