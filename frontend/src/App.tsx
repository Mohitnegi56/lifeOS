
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import Schedule from "./pages/Schedule";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Tasks from "./pages/Tasks";
import Learning from "./pages/Learning";
import Finance from "./pages/Finance";
import Knowledge from "./pages/Knowledge";
import Assistant from "./pages/Assistant";
import Settings from "./pages/Settings";

function RequireAuth() {
  const location = useLocation();

  if (!localStorage.getItem("access_token")) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return <Outlet />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/tasks" element={<Tasks />} />
            <Route path="/learning" element={<Learning />} />
            <Route path="/schedule" element={<Schedule />} />
            <Route path="/finance" element={<Finance />} />
            <Route path="/knowledge" element={<Knowledge />} />
            <Route path="/assistant" element={<Assistant />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
