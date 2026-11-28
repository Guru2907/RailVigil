import { Routes, Route } from "react-router-dom";
import RequireAuth from "../auth/RequireAuth.jsx";
import AppLayout from "../layouts/AppLayout.jsx";
import PublicLayout from "../layouts/PublicLayout.jsx";
import LandingPage from "../pages/public/LandingPage.jsx";
import Login from "../pages/public/Login.jsx";
import Signup from "../pages/public/Signup.jsx";
import VideoAnalysis from "../pages/private/VideoAnalysis.jsx";
import Incidents from "../pages/private/Incidents.jsx";
import IncidentDetails from "../pages/private/IncidentDetails.jsx";
import Dashboard from "../pages/private/Dashboard.jsx";
import MapView from "../pages/private/MapView.jsx";
import PhotoUpload from "../pages/private/PhotoUpload.jsx";
import PhotoDetails from "../pages/private/PhotoDetails.jsx";
import Profile from "../pages/private/Profile.jsx";
import Sites from "../pages/private/Sites.jsx";
import SiteDetails from "../pages/private/SiteDetails.jsx";
import Reports from "../pages/private/Reports.jsx";
import ReportDetails from "../pages/private/ReportDetails.jsx";
import NotFound from "../pages/NotFound.jsx";

export default function AppRouter() {
  return (
    <Routes>
      {/* Open to everyone: the landing page, logging in and signing up */}
      <Route element={<PublicLayout />}>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
      </Route>

      {/* The working app: needs a login (RequireAuth sends others to /login) */}
      <Route element={<AppLayout />}>
        <Route element={<RequireAuth />}>
          <Route path="/upload" element={<VideoAnalysis />} />
          <Route path="/incidents" element={<Incidents />} />
          <Route path="/incidents/:id" element={<IncidentDetails />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/map" element={<MapView />} />
          <Route path="/encroachment/upload" element={<PhotoUpload />} />
          <Route path="/photos/:id" element={<PhotoDetails />} />
          <Route path="/sites" element={<Sites />} />
          <Route path="/sites/:id" element={<SiteDetails />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/reports/:reportNo" element={<ReportDetails />} />
          <Route path="/profile" element={<Profile />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
