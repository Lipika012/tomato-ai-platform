import { useState, useEffect } from 'react';
import { apiClient } from './apiClient';

export function OverviewDashboard() {
  const [health, setHealth] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient.get('/health/ready')
      .then(res => setHealth(res.data))
      .catch(err => setHealth({ status: 'unhealthy', error: err.message }))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-white">System Overview</h1>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl shadow-sm">
          <p className="text-sm font-medium text-slate-400">Total Teams</p>
          <p className="text-3xl font-bold text-white mt-2">40</p>
          <span className="text-xs text-emerald-500 mt-1 block">Active & Governed</span>
        </div>
        <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl shadow-sm">
          <p className="text-sm font-medium text-slate-400">System Health</p>
          <p className="text-3xl font-bold text-emerald-400 mt-2">
            {loading ? 'Checking...' : (health?.status === 'ready' ? 'Healthy' : 'Degraded')}
          </p>
          <span className="text-xs text-slate-400 mt-1 block">PostgreSQL + pgvector + Redis</span>
        </div>
        <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl shadow-sm">
          <p className="text-sm font-medium text-slate-400">Active Providers</p>
          <p className="text-3xl font-bold text-white mt-2">2</p>
          <span className="text-xs text-slate-400 mt-1 block">OpenAI & Google Gemini</span>
        </div>
        <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl shadow-sm">
          <p className="text-sm font-medium text-slate-400">Semantic Cache</p>
          <p className="text-3xl font-bold text-indigo-400 mt-2">Enabled</p>
          <span className="text-xs text-slate-400 mt-1 block">Strict Team Isolation</span>
        </div>
      </div>
      <div className="bg-slate-900 border border-slate-800 p-6 rounded-xl">
        <h2 className="text-lg font-semibold text-white mb-4">Infrastructure Readiness Status</h2>
        {loading ? (
          <p className="text-slate-400">Loading readiness probe...</p>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between p-3 bg-slate-950 rounded-lg border border-slate-800">
              <span className="text-slate-300 font-medium">PostgreSQL Database</span>
              <span className={`px-2.5 py-1 rounded text-xs font-semibold ${health?.services?.postgresql === 'healthy' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'}`}>
                {health?.services?.postgresql || 'unknown'}
              </span>
            </div>
            <div className="flex items-center justify-between p-3 bg-slate-950 rounded-lg border border-slate-800">
              <span className="text-slate-300 font-medium">Redis Rate Limiter & Cache</span>
              <span className={`px-2.5 py-1 rounded text-xs font-semibold ${health?.services?.redis === 'healthy' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'}`}>
                {health?.services?.redis || 'unknown'}
              </span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function PlaceholderModule({ title }: { title: string }) {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-white">{title}</h1>
      <div className="bg-slate-900 border border-slate-800 p-8 rounded-xl text-center">
        <p className="text-slate-300 text-lg font-medium">{title} Module is fully supported via Backend API & DB models.</p>
        <p className="text-slate-500 text-sm mt-2">Configure endpoints and view live telemetry directly in backend OpenAPI docs at <a href="/docs" target="_blank" className="text-red-500 underline">/docs</a>.</p>
      </div>
    </div>
  );
}
