import { motion } from "framer-motion";
import { CheckSquare, Download, FileDown, Sparkles, Square, Wand2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { MarkdownRenderer } from "../components/chat/MarkdownRenderer";
import { useToast } from "../components/ui/ToastProvider";
import { apiClient } from "../services/apiClient";
import type { DocumentRecord, DocumentSummary } from "../types/api";

export default function SummariesPage() {
  const [searchParams] = useSearchParams();
  const preselected = searchParams.get("doc");
  const { pushToast } = useToast();

  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>(preselected ? [preselected] : []);
  const [generating, setGenerating] = useState(false);
  const [summary, setSummary] = useState<DocumentSummary | null>(null);

  useEffect(() => {
    apiClient
      .listDocuments()
      .then((docs) => {
        setDocuments(docs);
        if (preselected && docs.some((d) => d.document_id === preselected)) {
          setSelectedIds([preselected]);
        }
      })
      .catch(() => {});
  }, [preselected]);

  const toggleDoc = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleSummarize = async () => {
    if (selectedIds.length === 0) return;
    setGenerating(true);
    try {
      const res = await apiClient.summarizeDocuments(selectedIds);
      setSummary(res);
      pushToast({ type: "success", title: "Summary ready" });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Summarization failed",
        description: err instanceof Error ? err.message : "Could not generate summary",
      });
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (format: "txt" | "pdf") => {
    if (!summary) return;
    try {
      await apiClient.exportAnswer({
        question: `Document Summary (${summary.source_filenames.join(", ")})`,
        answer: summary.summary_text,
        sources: summary.source_filenames.map((name) => ({
          filename: name,
          location: "Document Summary",
          excerpt: "Included in summary.",
        })),
        format,
      });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Download failed",
        description: err instanceof Error ? err.message : "Could not export summary",
      });
    }
  };

  return (
    <div className="mx-auto grid max-w-7xl gap-6 text-white lg:grid-cols-12">
      <div className="space-y-4 lg:col-span-4">
        <div>
          <h1 className="text-2xl font-bold text-white sm:text-3xl">Summaries</h1>
          <p className="mt-1 text-sm text-[#8a9490]">
            Choose files to create a clean summary.
          </p>
        </div>

        <div className="rb-card rounded-3xl p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-bold text-white">
              Files ({selectedIds.length} selected)
            </h2>
          </div>

          {documents.length === 0 ? (
            <p className="rounded-xl border border-dashed border-white/[0.08] p-6 text-center text-xs text-[#8a9490]">
              Upload documents first to summarize them.
            </p>
          ) : (
            <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
              {documents.map((doc) => {
                const checked = selectedIds.includes(doc.document_id);
                return (
                  <button
                    key={doc.document_id}
                    type="button"
                    onClick={() => toggleDoc(doc.document_id)}
                    className={`flex w-full items-center gap-3 rounded-xl border p-3 text-left transition ${
                      checked
                        ? "border-[#10b981] bg-[#10b981]/15 text-white"
                        : "border-white/[0.08] bg-[#121716] text-[#8a9490] hover:text-white"
                    }`}
                  >
                    {checked ? (
                      <CheckSquare className="h-4 w-4 shrink-0 text-[#10b981]" />
                    ) : (
                      <Square className="h-4 w-4 shrink-0" />
                    )}
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold">{doc.filename}</p>
                      <p className="text-[10px] uppercase">{doc.file_type}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          <button
            type="button"
            onClick={handleSummarize}
            disabled={selectedIds.length === 0 || generating}
            className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#10b981] px-5 py-2.5 text-sm font-bold text-[#050807] transition hover:bg-[#22c55e] disabled:opacity-45"
          >
            <Wand2 className="h-4 w-4" />
            {generating ? "Summarizing..." : "Generate Summary"}
          </button>
        </div>
      </div>

      <div className="lg:col-span-8">
        {generating ? (
          <div className="rb-card space-y-3 rounded-3xl p-8">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#10b981]">
              <Sparkles className="h-4 w-4 animate-spin" />
              Creating your summary...
            </div>
            <div className="h-4 w-2/3 animate-pulse rounded bg-white/10" />
            <div className="h-4 w-full animate-pulse rounded bg-white/10" />
            <div className="h-4 w-5/6 animate-pulse rounded bg-white/10" />
          </div>
        ) : summary ? (
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            className="rb-card rounded-3xl p-6"
          >
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
              <div className="flex flex-wrap items-center gap-2">
                {summary.source_filenames.map((name) => (
                  <span
                    key={name}
                    className="rounded-full border border-white/[0.08] bg-[#121716] px-3 py-1 text-xs font-medium text-white"
                  >
                    {name}
                  </span>
                ))}
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleDownload("txt")}
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#121716] px-3.5 py-1.5 text-xs font-semibold text-white hover:border-[#10b981]/50"
                >
                  <Download className="h-3.5 w-3.5" />
                  TXT
                </button>
                <button
                  type="button"
                  onClick={() => handleDownload("pdf")}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[#10b981] px-3.5 py-1.5 text-xs font-bold text-[#050807] hover:bg-[#22c55e]"
                >
                  <FileDown className="h-3.5 w-3.5" />
                  PDF
                </button>
              </div>
            </div>

            <MarkdownRenderer content={summary.summary_text} />
          </motion.div>
        ) : (
          <div className="rb-card flex min-h-[340px] flex-col items-center justify-center rounded-3xl p-8 text-center">
            <Wand2 className="mb-3 h-10 w-10 text-[#10b981]" />
            <h2 className="text-lg font-bold text-white">Ready to Summarize</h2>
            <p className="mt-1 max-w-md text-sm text-[#8a9490]">
              Select one or more documents on the left to view a clear summary here.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
