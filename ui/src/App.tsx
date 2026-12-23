import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { lazy, Suspense, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { CursorSpotlight } from "./components/ui/CursorSpotlight";
import { ToastProvider } from "./components/ui/ToastProvider";
import { useReducedMotion } from "./hooks/useReducedMotion";

const SculpturalScene3D = lazy(() => import("./components/three/SculpturalScene3D"));
const LandingPage = lazy(() => import("./pages/LandingPage"));
const AuthPage = lazy(() => import("./pages/AuthPage"));
const ChatPage = lazy(() => import("./pages/ChatPage"));
const HistoryPage = lazy(() => import("./pages/HistoryPage"));

function RequireAuth({ children }: { children: JSX.Element }) {
  const token = localStorage.getItem("docana_token");
  if (!token) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

function AnimatedRoutes() {
  const location = useLocation();
  const reducedMotion = useReducedMotion();
  const [pulse, setPulse] = useState(0);
  const [curtainKey, setCurtainKey] = useState<string | null>(null);
  const isAppRoute = location.pathname.startsWith("/app");

  useEffect(() => {
    setPulse((p) => p + 1);
    if (!reducedMotion) {
      setCurtainKey(location.pathname);
      const timer = window.setTimeout(() => setCurtainKey(null), 400);
      return () => window.clearTimeout(timer);
    }
  }, [location.pathname, reducedMotion]);

  const routesContent = (
    <AnimatePresence mode="wait">
      <motion.div
        key={location.pathname}
        initial={
          reducedMotion
            ? { opacity: 0 }
            : { opacity: 0, scale: 0.96, y: 18, filter: "blur(6px)" }
        }
        animate={
          reducedMotion
            ? { opacity: 1 }
            : { opacity: 1, scale: 1, y: 0, filter: "blur(0px)" }
        }
        exit={
          reducedMotion
            ? { opacity: 0 }
            : { opacity: 0, scale: 0.94, y: -16, filter: "blur(6px)" }
        }
        transition={{ duration: reducedMotion ? 0.12 : 0.28, ease: [0.22, 1, 0.36, 1] }}
      >
        <Routes location={location}>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/app" element={<Navigate to="/app/chat" replace />} />
          <Route
            path="/app/chat"
            element={
              <RequireAuth>
                <ChatPage />
              </RequireAuth>
            }
          />
          <Route
            path="/app/chat/:conversationId"
            element={
              <RequireAuth>
                <ChatPage />
              </RequireAuth>
            }
          />
          <Route
            path="/app/history"
            element={
              <RequireAuth>
                <HistoryPage />
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/app/chat" replace />} />
        </Routes>
      </motion.div>
    </AnimatePresence>
  );

  return (
    <div className="micro-grain relative min-h-screen bg-[#050807] text-white">
      <Suspense fallback={null}>
        <SculpturalScene3D transitionPulse={pulse} reducedMotion={reducedMotion} />
      </Suspense>

      <CursorSpotlight reducedMotion={reducedMotion} />

      <AnimatePresence>
        {curtainKey && !reducedMotion && (
          <motion.div
            key={curtainKey}
            aria-hidden="true"
            initial={{ scaleY: 0, originY: 1 }}
            animate={{ scaleY: [0, 1, 0], originY: [1, 1, 0] }}
            transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
            className="pointer-events-none fixed inset-0 z-50 border-t-2 border-b-2 border-[#22c55e] bg-[#050807]/90"
          />
        )}
      </AnimatePresence>

      <Suspense
        fallback={
          <div className="flex min-h-screen items-center justify-center text-sm text-[#8a9490]">
            Loading...
          </div>
        }
      >
        {isAppRoute ? <AppShell>{routesContent}</AppShell> : routesContent}
      </Suspense>
    </div>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ToastProvider>
        <BrowserRouter>
          <AnimatedRoutes />
        </BrowserRouter>
      </ToastProvider>
    </MotionConfig>
  );
}
