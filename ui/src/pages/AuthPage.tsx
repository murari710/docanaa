import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, CheckCircle2, KeyRound, Lock, Mail, Sparkles } from "lucide-react";
import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export default function AuthPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [step, setStep] = useState<"form" | "otp">("form");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const switchMode = (next: "login" | "signup") => {
    setMode(next);
    setStep("form");
    setError(null);
    setInfo(null);
    setOtp("");
  };

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Sign in failed.");
      localStorage.setItem("docana_token", data.token);
      localStorage.setItem("docana_email", data.email);
      navigate("/app/chat", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleRequestOtp = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    if (!email.trim().toLowerCase().endsWith("@gmail.com")) {
      setError("Only @gmail.com Google accounts are allowed.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/signup/request-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to send OTP.");
      setInfo(data.message || `OTP sent to ${email}`);
      setStep("otp");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/signup/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, otp, password }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "OTP verification failed.");
      localStorage.setItem("docana_token", data.token);
      localStorage.setItem("docana_email", data.email);
      navigate("/app/chat", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "OTP verification failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative z-10 flex min-h-screen items-center justify-center px-4 py-12">
      <motion.div
        initial={{ opacity: 0, y: 20, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="w-full max-w-md rounded-3xl border border-white/[0.08] bg-[#0e1312]/90 p-8 shadow-2xl backdrop-blur-xl"
      >
        {/* Header */}
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#22c55e]/15 text-[#22c55e]">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-white">Docana AI</h1>
              <p className="text-xs text-[#8a9490]">Google (@gmail.com) access only</p>
            </div>
          </div>
        </div>

        {/* Mode Tabs */}
        <div className="mb-6 grid grid-cols-2 gap-1 rounded-2xl border border-white/[0.06] bg-[#090d0c] p-1">
          <button
            type="button"
            onClick={() => switchMode("login")}
            className={`rounded-xl py-2 text-sm font-medium transition ${
              mode === "login"
                ? "bg-[#22c55e] text-[#050807]"
                : "text-[#8a9490] hover:text-white"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => switchMode("signup")}
            className={`rounded-xl py-2 text-sm font-medium transition ${
              mode === "signup"
                ? "bg-[#22c55e] text-[#050807]"
                : "text-[#8a9490] hover:text-white"
            }`}
          >
            Sign Up
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-xl border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
            {error}
          </div>
        )}

        {info && (
          <div className="mb-4 flex items-center gap-2 rounded-xl border border-[#22c55e]/30 bg-[#22c55e]/10 px-3.5 py-2.5 text-xs text-[#22c55e]">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{info}</span>
          </div>
        )}

        <AnimatePresence mode="wait">
          {mode === "login" ? (
            <motion.form
              key="login-form"
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 10 }}
              onSubmit={handleLogin}
              className="space-y-4"
            >
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#8a9490]">
                  Gmail Address
                </label>
                <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#090d0c] px-3.5 py-2.5 focus-within:border-[#22c55e]/60">
                  <Mail className="h-4 w-4 text-[#8a9490]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@gmail.com"
                    className="w-full bg-transparent text-sm text-white placeholder:text-[#8a9490]/60 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#8a9490]">
                  Password
                </label>
                <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#090d0c] px-3.5 py-2.5 focus-within:border-[#22c55e]/60">
                  <Lock className="h-4 w-4 text-[#8a9490]" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full bg-transparent text-sm text-white placeholder:text-[#8a9490]/60 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#22c55e] py-2.5 text-sm font-semibold text-[#050807] transition hover:bg-[#16a34a] disabled:opacity-50"
              >
                {loading ? "Signing in..." : "Sign In"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </motion.form>
          ) : step === "form" ? (
            <motion.form
              key="signup-form"
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -10 }}
              onSubmit={handleRequestOtp}
              className="space-y-4"
            >
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#8a9490]">
                  Google Account (Gmail only)
                </label>
                <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#090d0c] px-3.5 py-2.5 focus-within:border-[#22c55e]/60">
                  <Mail className="h-4 w-4 text-[#8a9490]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@gmail.com"
                    className="w-full bg-transparent text-sm text-white placeholder:text-[#8a9490]/60 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#8a9490]">
                  Create Password (min 6 chars)
                </label>
                <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#090d0c] px-3.5 py-2.5 focus-within:border-[#22c55e]/60">
                  <Lock className="h-4 w-4 text-[#8a9490]" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full bg-transparent text-sm text-white placeholder:text-[#8a9490]/60 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#22c55e] py-2.5 text-sm font-semibold text-[#050807] transition hover:bg-[#16a34a] disabled:opacity-50"
              >
                {loading ? "Sending OTP..." : "Send OTP to Gmail"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </motion.form>
          ) : (
            <motion.form
              key="otp-form"
              initial={{ opacity: 0, x: 10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -10 }}
              onSubmit={handleVerifyOtp}
              className="space-y-4"
            >
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#8a9490]">
                  Enter 6-Digit OTP sent to {email}
                </label>
                <div className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#090d0c] px-3.5 py-2.5 focus-within:border-[#22c55e]/60">
                  <KeyRound className="h-4 w-4 text-[#22c55e]" />
                  <input
                    type="text"
                    required
                    maxLength={6}
                    value={otp}
                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
                    placeholder="123456"
                    className="w-full bg-transparent text-center text-lg font-semibold tracking-[0.4em] text-white placeholder:text-[#8a9490]/50 focus:outline-none"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading || otp.length !== 6}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#22c55e] py-2.5 text-sm font-semibold text-[#050807] transition hover:bg-[#16a34a] disabled:opacity-50"
              >
                {loading ? "Verifying..." : "Verify & Create Account"}
                <ArrowRight className="h-4 w-4" />
              </button>

              <button
                type="button"
                onClick={() => setStep("form")}
                className="w-full text-center text-xs text-[#8a9490] hover:text-white"
              >
                Change Gmail or resend OTP
              </button>
            </motion.form>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  );
}
