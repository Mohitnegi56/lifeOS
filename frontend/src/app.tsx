
import { BrowserRouter, Routes, Route } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import Dashboard from "./pages/dashboard";

function Placeholder({ title }: { title: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-8">
      <h2 className="text-2xl font-bold text-slate-900">{title}</h2>
      <p className="mt-2 text-slate-500">This module is under development.</p>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/tasks" element={<Placeholder title="Tasks" />} />
          <Route path="/learning" element={<Placeholder title="Learning" />} />
          <Route path="/finance" element={<Placeholder title="Finance" />} />
          <Route path="/knowledge" element={<Placeholder title="Knowledge" />} />
          <Route path="/assistant" element={<Placeholder title="AI Assistant" />} />
          <Route path="/settings" element={<Placeholder title="Settings" />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
