import { AnimatePresence, motion } from "framer-motion";
import { ChevronDown, FileText } from "lucide-react";
import { useState } from "react";
import type { SourceCitation } from "../../types/api";

export function SourceCitationCards({ sources }: { sources: SourceCitation[] }) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="mt-3 space-y-2 border-t border-white/[0.08] pt-3">
      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8a9490]">
        Sources
      </p>
      <div className="grid gap-2 sm:grid-cols-2">
        {sources.map((src, idx) => {
          const isOpen = expandedIdx === idx;
          const locLabel = src.page_number ? `Page ${src.page_number}` : src.location;

          return (
            <motion.div
              key={`${src.chunk_id ?? src.filename}-${idx}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.05 }}
              className="rounded-xl border border-white/[0.08] bg-[#050807]/80 p-2.5"
            >
              <button
                type="button"
                onClick={() => setExpandedIdx(isOpen ? null : idx)}
                className="flex w-full items-center justify-between gap-2 text-left"
              >
                <div className="flex min-w-0 items-center gap-2">
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#10b981]/15 text-[#10b981]">
                    <FileText className="h-3.5 w-3.5" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-white">{src.filename}</p>
                    <p className="text-[10px] text-[#8a9490]">{locLabel}</p>
                  </div>
                </div>
                <ChevronDown
                  className={`h-4 w-4 shrink-0 text-[#8a9490] transition-transform ${
                    isOpen ? "rotate-180 text-[#10b981]" : ""
                  }`}
                />
              </button>

              <AnimatePresence initial={false}>
                {isOpen && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: "auto", opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.22 }}
                    className="overflow-hidden"
                  >
                    <p className="mt-2.5 border-t border-white/[0.08] pt-2 text-xs leading-relaxed text-[#8a9490]">
                      &ldquo;{src.excerpt}&rdquo;
                    </p>
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
