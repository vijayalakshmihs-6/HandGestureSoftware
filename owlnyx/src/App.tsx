import { lazy, Suspense } from 'react';
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import { AppLayout } from '@/components/layout/AppLayout';
import { useAuth } from '@/context/AuthContext';
import { ProfileProvider } from '@/context/ProfileContext';
import { RecognitionProvider } from '@/context/RecognitionContext';
import { ToastProvider } from '@/context/ToastContext';
import AuthPage from '@/pages/Auth';
import DashboardPage from '@/pages/Dashboard';
import GesturesPage from '@/pages/Gestures';
import EnrollGesturePage from '@/pages/EnrollGesture';
import MappingsPage from '@/pages/Mappings';
import SettingsPage from '@/pages/Settings';
import AboutPage from '@/pages/About';

// Charts are the largest dependency, and only this page needs them.
const PerformancePage = lazy(() => import('@/pages/Performance'));

function RequireAuth() {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <main className="grid min-h-full place-items-center text-sm text-muted" role="status">Loading Owlnyx…</main>;
  // The page that was asked for is remembered, so signing in lands there rather than on the dashboard.
  if (!user) return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />;
  return <Outlet />;
}

function SignedInProviders() {
  return (
    <RecognitionProvider>
      <ProfileProvider><Outlet /></ProfileProvider>
    </RecognitionProvider>
  );
}

const pageFallback = <p className="text-sm text-muted" role="status">Loading…</p>;

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route path="/login" element={<AuthPage />} />
        <Route path="/signup" element={<AuthPage registering />} />
        <Route element={<RequireAuth />}>
          <Route element={<SignedInProviders />}>
            <Route element={<AppLayout />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/gestures" element={<GesturesPage />} />
              <Route path="/gestures/enroll" element={<EnrollGesturePage />} />
              <Route path="/mappings" element={<MappingsPage />} />
              <Route path="/performance" element={<Suspense fallback={pageFallback}><PerformancePage /></Suspense>} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Route>
          </Route>
        </Route>
      </Routes>
    </ToastProvider>
  );
}
