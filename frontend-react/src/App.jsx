import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useDashboardData } from "./hooks/useDashboardData.js";
import { isActive } from "./lib/metrics.js";
import { useAuth } from "./auth/AuthContext.jsx";
import Sidebar from "./components/Sidebar.jsx";
import Topbar from "./components/Topbar.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Register from "./pages/Register.jsx";
import Evaluations from "./pages/Evaluations.jsx";
import ComingSoon from "./pages/ComingSoon.jsx";

// Loads the registers once and shares them with the top bar and the dashboard.
function Shell({ user, onSignOut }) {
  const data = useDashboardData();
  return (
    <div className="shell">
      <Sidebar role={user.role} />
      <div className="main">
        <Topbar user={user} activeIncidents={data.incidents.filter(isActive).length} onSignOut={onSignOut} />
        <div className="content"><Outlet context={data} /></div>
      </div>
    </div>
  );
}

function Layout() {
  const { user, loading, signOut } = useAuth();
  if (loading) return <div className="splash">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Shell user={user} onSignOut={signOut} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="incidents" element={<Register title="Incidents" path="/incidents" />} />
        <Route path="resources" element={<Register title="Resources" path="/resources" />} />
        <Route path="hospitals" element={<Register title="Hospitals" path="/hospitals" />} />
        <Route path="shelters" element={<Register title="Shelters" path="/shelters" />} />
        <Route path="evaluations" element={<Evaluations />} />
        <Route path="soon/:name" element={<ComingSoon />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
