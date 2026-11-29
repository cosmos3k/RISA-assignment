import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/layout/Layout";
import Overview from "./pages/Overview";
import Sponsors from "./pages/Sponsors";
import Strategies from "./pages/Strategies";
import Revenue from "./pages/Revenue";
import Actions from "./pages/Actions";
import HistoryPage from "./pages/History";
import Methodology from "./pages/Methodology";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="sponsors" element={<Sponsors />} />
        <Route path="strategies" element={<Strategies />} />
        <Route path="revenue" element={<Revenue />} />
        <Route path="actions" element={<Actions />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="methodology" element={<Methodology />} />
        {/* old links keep working */}
        <Route path="pipeline" element={<Navigate to="/sponsors" replace />} />
        <Route path="crm" element={<Navigate to="/sponsors?tab=directory" replace />} />
        <Route path="campaigns" element={<Navigate to="/strategies" replace />} />
        <Route path="experiments" element={<Navigate to="/strategies" replace />} />
        <Route path="finance" element={<Navigate to="/revenue" replace />} />
        <Route path="planner" element={<Navigate to="/revenue?tab=planner" replace />} />
        <Route path="tasks" element={<Navigate to="/actions" replace />} />
        <Route path="*" element={<div className="p-6 text-stone">Page not found.</div>} />
      </Route>
    </Routes>
  );
}
