import { Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, Users, Server, GitBranch, Wallet,
  Database, ShieldCheck, FileText, BarChart2, MessageSquare, Settings
} from 'lucide-react';

export default function Sidebar() {
  const location = useLocation();
  const navItems = [
    { path: '/', label: 'Overview', icon: LayoutDashboard },
    { path: '/teams', label: 'Teams & Budgets', icon: Users },
    { path: '/providers', label: 'Providers', icon: Server },
    { path: '/routing', label: 'Intelligent Routing', icon: GitBranch },
    { path: '/budgets', label: 'Budgets & Usage', icon: Wallet },
    { path: '/cache', label: 'Semantic Cache', icon: Database },
    { path: '/guardrails', label: 'Guardrails & PII', icon: ShieldCheck },
    { path: '/prompts', label: 'Prompt Registry', icon: FileText },
    { path: '/eval', label: 'Evaluation', icon: BarChart2 },
    { path: '/observability', label: 'Observability', icon: BarChart2 },
    { path: '/refunds', label: 'Refund Agent', icon: MessageSquare },
    { path: '/settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside className="w-64 bg-slate-900 text-slate-300 flex flex-col h-screen fixed left-0 top-0 border-r border-slate-800">
      <div className="p-6 border-b border-slate-800 flex items-center space-x-3">
        <div className="w-8 h-8 bg-red-600 rounded-lg flex items-center justify-center font-bold text-white">🍅</div>
        <span className="text-xl font-bold text-white tracking-wider">Tomato AI</span>
      </div>
      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-1">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = location.pathname === item.path;
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`flex items-center space-x-3 px-4 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                active
                  ? 'bg-red-600/10 text-red-500 border border-red-600/20'
                  : 'hover:bg-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              <Icon className="w-5 h-5" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
      <div className="p-4 border-t border-slate-800 text-xs text-slate-500">
        Tomato AI Gateway v1.0.0
      </div>
    </aside>
  );
}
