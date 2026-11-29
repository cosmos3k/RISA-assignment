import { Route, Routes } from "react-router-dom";
import Layout from "./components/layout/Layout";
import Overview from "./pages/Overview";
import Pipeline from "./pages/Pipeline";
import CRM from "./pages/CRM";
import Campaigns from "./pages/Campaigns";
import Experiments from "./pages/Experiments";
import Finance from "./pages/Finance";
import Tasks from "./pages/Tasks";
import Planner from "./pages/Planner";
import Methodology from "./pages/Methodology";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="pipeline" element={<Pipeline />} />
        <Route path="crm" element={<CRM />} />
        <Route path="campaigns" element={<Campaigns />} />
        <Route path="experiments" element={<Experiments />} />
        <Route path="finance" element={<Finance />} />
        <Route path="tasks" element={<Tasks />} />
        <Route path="planner" element={<Planner />} />
        <Route path="methodology" element={<Methodology />} />
        <Route path="*" element={<div className="p-6 text-stone">Page not found.</div>} />
      </Route>
    </Routes>
  );
}
