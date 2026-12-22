import { motion } from "framer-motion";
import { Check, FileSearch, Sparkles } from "lucide-react";
import type { ProcessingStage } from "../../types/api";

const SIMPLE_STEPS = [
  { key: "searching", label: "Reading your files", icon: FileSearch },
  { key: "writing", label: "Writing answer", icon: Sparkles },
];

export function AIProcessingVisualizer({ stage }: { stage: ProcessingStage }) {
  if (stage === "idle") return null;

  const currentIdx =
    stage === "query_received" || stage === "searching_knowledge" || stage === "retrieving_passages"
      ? 0
      : stage === "generating_response"
      ? 1
      : 2;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="rb-card mb-4 flex items-center justify-center gap-6 rounded-full px-5 py-2.5"
    >
      {SIMPLE_STEPS.map((step, idx) => {
        const Icon = step.icon;
        const done = currentIdx > idx;
        const active = currentIdx === idx;
        return (
          <div key={step.key} className="flex items-center gap-2">
            <div
              className={`flex h-6 w-6 items-center justify-center rounded-full border ${
                done
                  ? "border-[#10b981] bg-[#10b981]/20 text-[#10b981]"
                  : active
                  ? "border-[#22c55e] bg-[#10b981]/15 text-[#22c55e] animate-pulse"
                  : "border-white/[0.08] bg-[#121716] text-[#8a9490]"
              }`}
            >
              {done ? <Check className="h-3.5 w-3.5" /> : <Icon className="h-3.5 w-3.5" />}
            </div>
            <span className={`text-xs font-medium ${done || active ? "text-white" : "text-[#8a9490]"}`}>
              {step.label}
            </span>
          </div>
        );
      })}
    </motion.div>
  );
}
