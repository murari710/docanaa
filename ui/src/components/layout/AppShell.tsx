import { AnimatePresence, motion } from "framer-motion";
import { History, Menu, MessageSquare, Plus, Sparkles, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { apiClient } from "../../services/apiClient";
import type { HealthStatus } from "../../types/api";

const NAV_ITEMS = [
  { to: "/app/chat", label: "AI Chat", icon: MessageSquare },
  { to: "/app/history", label: "History", icon: History },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    apiClient
      .getHealth()
      .then((h) => {
        if (active) setHealth(h);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [location.pathname]);

  const handleNewChat = async () => {
    try {
      const conv = await apiClient.createConversation("New Conversation");
      navigate(`/app/chat/${conv.conversation_id}`);
    } catch {
      navigate("/app/chat");
    }
  };

  return (
    <div className="relative z-20 flex min-h-screen w-full flex-col">
      <header className="sticky top-0 z-40 border-b border-white/[0.08] bg-[#050807]/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#22c55e] text-[#050807] shadow-[0_0_20px_-4px_rgba(34,197,94,0.8)]">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="hidden sm:block">
              <p className="text-sm font-bold tracking-tight text-white">
                Docana<span className="text-[#22c55e]">AI</span>
              </p>
              <p className="text-[10px] font-medium text-[#8a9490]">
                {health ? (health.gemini_configured ? "Ready" : "Setup Required") : "Connecting..."}
              </p>
            </div>
          </Link>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 sm:flex">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `relative flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                      isActive ? "text-[#050807]" : "text-[#8a9490] hover:text-white"
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      {isActive && (
                        <motion.span
                          layoutId="docana-nav-pill"
                          transition={{ type: "spring", stiffness: 380, damping: 30 }}
                          className="absolute inset-0 rounded-full bg-[#22c55e]"
                        />
                      )}
                      <Icon className="relative z-10 h-3.5 w-3.5" />
                      <span className="relative z-10">{item.label}</span>
                    </>
                  )}
                </NavLink>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 rounded-full bg-[#22c55e] px-4 py-1.5 text-xs font-bold text-[#050807] shadow-[0_0_20px_-4px_rgba(34,197,94,0.75)] transition hover:bg-[#16a34a]"
            >
              <Plus className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">New Chat</span>
            </button>

            <button
              type="button"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileOpen(true)}
              className="rounded-full border border-white/[0.08] bg-[#0e1312] p-2 text-white sm:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 z-40 bg-black/75 backdrop-blur-sm sm:hidden"
            />
            <motion.aside
              initial={{ x: -270 }}
              animate={{ x: 0 }}
              exit={{ x: -270 }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="fixed inset-y-0 left-0 z-50 flex w-64 flex-col justify-between border-r border-white/[0.08] bg-[#090d0c] p-5 sm:hidden"
            >
              <div>
                <div className="mb-6 flex items-center justify-between">
                  <span className="text-base font-bold text-white">
                    Docana<span className="text-[#22c55e]">AI</span>
                  </span>
                  <button
                    type="button"
                    aria-label="Close navigation menu"
                    onClick={() => setMobileOpen(false)}
                    className="rounded-lg p-1 text-[#8a9490] hover:text-white"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
                <nav className="space-y-1.5">
                  {NAV_ITEMS.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        className={({ isActive }) =>
                          `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold ${
                            isActive
                              ? "bg-[#22c55e] text-[#050807]"
                              : "text-[#8a9490] hover:bg-[#0e1312] hover:text-white"
                          }`
                        }
                      >
                        <Icon className="h-4 w-4" />
                        {item.label}
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">{children}</main>
    </div>
  );
}
