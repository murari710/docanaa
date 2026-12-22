import { motion } from "framer-motion";
import { ArrowRight, History, MessageSquare, Sparkles } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function LandingPage() {
  const navigate = useNavigate();

  return (
    <div className="relative z-20 min-h-screen overflow-x-hidden text-white">
      <header className="sticky top-0 z-30 border-b border-white/[0.08] bg-[#050807]/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#22c55e] text-[#050807] shadow-[0_0_20px_-4px_rgba(34,197,94,0.8)]">
              <Sparkles className="h-4 w-4" />
            </div>
            <span className="text-base font-bold tracking-tight text-white">
              Docana<span className="text-[#22c55e]">AI</span>
            </span>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate("/app/history")}
              className="hidden rounded-full px-4 py-1.5 text-xs font-semibold text-[#8a9490] transition hover:text-white sm:inline-flex"
            >
              History
            </button>
            <button
              type="button"
              onClick={() => navigate("/app/chat")}
              className="inline-flex items-center gap-2 rounded-full bg-[#22c55e] px-5 py-2 text-xs font-bold text-[#050807] shadow-[0_0_24px_-4px_rgba(34,197,94,0.75)] transition hover:bg-[#16a34a]"
            >
              Open AI Chat
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      <section className="mx-auto flex min-h-[78vh] max-w-5xl flex-col items-center justify-center px-6 pt-10 pb-16 text-center">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/[0.08] bg-[#0e1312] px-4 py-1.5 text-xs font-semibold text-[#22c55e]"
        >
          <span className="h-2 w-2 animate-ping rounded-full bg-[#22c55e]" />
          Document Intelligence Assistant
        </motion.div>

        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.06 }}
          className="text-4xl leading-[1.06] font-extrabold tracking-tight text-white sm:text-6xl lg:text-7xl"
        >
          Your Documents.
          <br />
          Your Knowledge.
          <br />
          <span className="text-[#22c55e]">Powered by AI.</span>
        </motion.h1>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.12 }}
          className="rb-card mx-auto mt-7 max-w-2xl rounded-2xl px-6 py-4"
        >
          <p className="text-sm leading-relaxed text-[#8a9490] sm:text-base">
            Upload files, ask questions, and generate clean summaries in one unified workspace.
          </p>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.18 }}
          className="mt-8 flex flex-wrap items-center justify-center gap-4"
        >
          <button
            type="button"
            onClick={() => navigate("/app/chat")}
            className="inline-flex items-center gap-2 rounded-full bg-[#22c55e] px-7 py-3.5 text-sm font-bold text-[#050807] shadow-[0_0_28px_-6px_rgba(34,197,94,0.75)] transition hover:bg-[#16a34a]"
          >
            <MessageSquare className="h-4 w-4" />
            AI Chat &amp; Files
          </button>
          <button
            type="button"
            onClick={() => navigate("/app/history")}
            className="inline-flex items-center gap-2 rounded-full border border-white/[0.08] bg-[#0e1312] px-7 py-3.5 text-sm font-semibold text-white transition hover:border-[#22c55e]/50"
          >
            <History className="h-4 w-4" />
            History
          </button>
        </motion.div>
      </section>
    </div>
  );
}
