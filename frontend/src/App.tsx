import React, { Suspense, useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'sonner';
import { CommandPalette } from './components/ui/CommandPalette';
import { SkeletonCard } from './components/ui/Primitives';
import { AuthProvider } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { CitizenLayout } from './layouts/CitizenLayout';
import { StaffLayout } from './layouts/StaffLayout';

// Route-level lazy loading for fast initial load
const HomePage = React.lazy(() => import('./pages/citizen/HomePage').then((m) => ({ default: m.HomePage })));
const ReportIssueWizard = React.lazy(() =>
  import('./pages/citizen/ReportIssueWizard').then((m) => ({ default: m.ReportIssueWizard }))
);
const TrackComplaintPage = React.lazy(() =>
  import('./pages/citizen/TrackComplaintPage').then((m) => ({ default: m.TrackComplaintPage }))
);
const MyComplaintsPage = React.lazy(() =>
  import('./pages/citizen/MyComplaintsPage').then((m) => ({ default: m.MyComplaintsPage }))
);
const CommunityIssuesPage = React.lazy(() =>
  import('./pages/citizen/CommunityIssuesPage').then((m) => ({ default: m.CommunityIssuesPage }))
);
const HelpPage = React.lazy(() => import('./pages/citizen/HelpPage').then((m) => ({ default: m.HelpPage })));
const LoginPage = React.lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.LoginPage })));
const ProfilePage = React.lazy(() => import('./pages/AuthPages').then((m) => ({ default: m.ProfilePage })));

const StaffDashboardPage = React.lazy(() =>
  import('./pages/staff/StaffDashboardPage').then((m) => ({ default: m.StaffDashboardPage }))
);
const DepartmentWorkspacePage = React.lazy(() =>
  import('./pages/staff/DepartmentWorkspacePage').then((m) => ({ default: m.DepartmentWorkspacePage }))
);
const ManualReviewWorkspacePage = React.lazy(() =>
  import('./pages/staff/ManualReviewWorkspacePage').then((m) => ({ default: m.ManualReviewWorkspacePage }))
);
const MLIntelligenceLabPage = React.lazy(() =>
  import('./pages/staff/MLIntelligenceLabPage').then((m) => ({ default: m.MLIntelligenceLabPage }))
);
const GeoInsightsPage = React.lazy(() =>
  import('./pages/staff/GeoInsightsPage').then((m) => ({ default: m.GeoInsightsPage }))
);
const EscalationsPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.EscalationsPage }))
);
const DuplicatesPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.DuplicatesPage }))
);
const ModelFeedbackPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.ModelFeedbackPage }))
);
const UsersAdminPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.UsersAdminPage }))
);
const AuditLogsPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.AuditLogsPage }))
);
const SettingsDemoPage = React.lazy(() =>
  import('./pages/staff/OperationsPages').then((m) => ({ default: m.SettingsDemoPage }))
);

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 20_000, refetchOnWindowFocus: false } },
});

const PageFallback = () => (
  <div className="max-w-5xl mx-auto p-6">
    <SkeletonCard rows={4} />
  </div>
);

export function App() {
  const [commandOpen, setCommandOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandOpen((o) => !o);
      }
      if (e.key === 'Escape') setCommandOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <BrowserRouter>
            <Suspense fallback={<PageFallback />}>
              <Routes>
                <Route element={<CitizenLayout onOpenCommand={() => setCommandOpen(true)} />}>
                  <Route path="/" element={<HomePage />} />
                  <Route path="/report" element={<ReportIssueWizard />} />
                  <Route path="/track" element={<TrackComplaintPage />} />
                  <Route path="/my-complaints" element={<MyComplaintsPage />} />
                  <Route path="/community" element={<CommunityIssuesPage />} />
                  <Route path="/help" element={<HelpPage />} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/profile" element={<ProfilePage />} />
                </Route>

                <Route path="/staff" element={<StaffLayout onOpenCommand={() => setCommandOpen(true)} />}>
                  <Route index element={<Navigate to="dashboard" replace />} />
                  <Route path="dashboard" element={<StaffDashboardPage />} />
                  <Route path="complaints" element={<DepartmentWorkspacePage />} />
                  <Route path="review" element={<ManualReviewWorkspacePage />} />
                  <Route path="escalations" element={<EscalationsPage />} />
                  <Route path="duplicates" element={<DuplicatesPage />} />
                  <Route path="geo" element={<GeoInsightsPage />} />
                  <Route path="analytics" element={<StaffDashboardPage />} />
                  <Route path="ml-lab" element={<MLIntelligenceLabPage />} />
                  <Route path="feedback" element={<ModelFeedbackPage />} />
                  <Route path="users" element={<UsersAdminPage />} />
                  <Route path="audit" element={<AuditLogsPage />} />
                  <Route path="settings" element={<SettingsDemoPage />} />
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>

            <CommandPalette open={commandOpen} onClose={() => setCommandOpen(false)} />
            <Toaster position="bottom-right" richColors />
          </BrowserRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
