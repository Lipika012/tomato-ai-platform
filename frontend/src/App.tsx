import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Sidebar from './Sidebar';
import { OverviewDashboard, PlaceholderModule } from './Dashboard';
import './index.css';

function AppContent() {
  return (
    <div className="flex bg-slate-950 min-h-screen text-slate-100 font-sans">
      <Sidebar />
      <main className="flex-1 ml-64 p-8 overflow-y-auto">
        <Routes>
          <Route path="/" element={<OverviewDashboard />} />
          <Route path="/teams" element={<PlaceholderModule title="Team Management & Budgets" />} />
          <Route path="/providers" element={<PlaceholderModule title="Provider Management & Adapters" />} />
          <Route path="/routing" element={<PlaceholderModule title="Intelligent Routing & Chaos Testing" />} />
          <Route path="/budgets" element={<PlaceholderModule title="Budgets, Usage & Atomic Settlement" />} />
          <Route path="/cache" element={<PlaceholderModule title="Semantic Cache Monitoring" />} />
          <Route path="/guardrails" element={<PlaceholderModule title="Guardrails & PII Redaction" />} />
          <Route path="/prompts" element={<PlaceholderModule title="Prompt Registry & Versioning" />} />
          <Route path="/eval" element={<PlaceholderModule title="Evaluation & Model Comparisons" />} />
          <Route path="/observability" element={<PlaceholderModule title="Observability & Telemetry" />} />
          <Route path="/refunds" element={<PlaceholderModule title="Tomato Refund Resolution Agent" />} />
          <Route path="/settings" element={<PlaceholderModule title="Platform Settings & Governance" />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

const rootElement = document.getElementById('root');
if (rootElement) {
  ReactDOM.createRoot(rootElement).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}
