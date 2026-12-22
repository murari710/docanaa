import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  CheckCircle2,
  FileCode2,
  FileSpreadsheet,
  FileText,
  Search,
  Trash2,
  UploadCloud,
  Wand2,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useToast } from "../components/ui/ToastProvider";
import { apiClient } from "../services/apiClient";
import type { BatchUploadResponse, DocumentRecord } from "../types/api";

function FileTypeIcon({ fileType }: { fileType: string }) {
  const ft = fileType.toLowerCase();
  if (ft === "pdf") return <FileText className="h-5 w-5 text-[#10b981]" />;
  if (ft === "docx") return <FileSpreadsheet className="h-5 w-5 text-[#22c55e]" />;
  return <FileCode2 className="h-5 w-5 text-[#10b981]" />;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [lastBatch, setLastBatch] = useState<BatchUploadResponse | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { pushToast } = useToast();
  const navigate = useNavigate();

  const fetchDocs = useCallback(async () => {
    try {
      const list = await apiClient.listDocuments();
      setDocuments(list);
    } catch (err) {
      pushToast({
        type: "error",
        title: "Could not load documents",
        description: err instanceof Error ? err.message : "Server unavailable",
      });
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => {
    fetchDocs();
  }, [fetchDocs]);

  const handleFiles = async (fileList: FileList | File[]) => {
    const selected = Array.from(fileList);
    if (selected.length === 0) return;

    setUploading(true);
    setUploadProgress(5);
    try {
      const result = await apiClient.uploadDocuments(selected, (pct) =>
        setUploadProgress(Math.max(10, pct))
      );
      setLastBatch(result);
      if (result.succeeded.length > 0) {
        pushToast({
          type: "success",
          title: `Added ${result.succeeded.length} document(s)`,
          description: "Ready for questions and summaries.",
        });
      }
      if (result.duplicates.length > 0) {
        pushToast({
          type: "info",
          title: "Already uploaded",
          description: result.duplicates.map((d) => d.filename).join(", "),
        });
      }
      if (result.failed.length > 0) {
        pushToast({
          type: "error",
          title: `${result.failed.length} file(s) could not be added`,
          description: result.failed[0].reason,
        });
      }
      await fetchDocs();
    } catch (err) {
      pushToast({
        type: "error",
        title: "Upload failed",
        description: err instanceof Error ? err.message : "Could not process files",
      });
    } finally {
      setUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    if (event.dataTransfer.files) {
      handleFiles(event.dataTransfer.files);
    }
  };

  const handleDelete = async (doc: DocumentRecord) => {
    try {
      await apiClient.deleteDocument(doc.document_id);
      setDocuments((prev) => prev.filter((item) => item.document_id !== doc.document_id));
      pushToast({
        type: "success",
        title: "Document removed",
        description: doc.filename,
      });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not remove document",
      });
    }
  };

  const filteredDocs = documents.filter((d) =>
    d.filename.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="mx-auto grid max-w-7xl gap-6 text-white lg:grid-cols-12">
      <div className="space-y-4 lg:col-span-5">
        <div>
          <h1 className="text-2xl font-bold text-white sm:text-3xl">Documents</h1>
          <p className="mt-1 text-sm text-[#8a9490]">
            Upload PDF, Word, or text files to chat with them.
          </p>
        </div>

        <motion.div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          onClick={() => !uploading && fileInputRef.current?.click()}
          animate={{ scale: dragging ? 1.01 : 1 }}
          className={`rb-card relative cursor-pointer overflow-hidden rounded-3xl border-2 border-dashed p-8 text-center transition-all ${
            dragging
              ? "border-[#10b981] shadow-[0_0_40px_-8px_rgba(16,185,129,0.55)]"
              : "border-white/[0.15] hover:border-[#10b981]/60"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.docx,.txt"
            className="hidden"
            onChange={(e) => e.target.files && handleFiles(e.target.files)}
          />

          <motion.div
            animate={uploading || dragging ? { y: [-5, 5, -5] } : { y: 0 }}
            transition={{ repeat: uploading || dragging ? Infinity : 0, duration: 1.4 }}
            className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-white/[0.08] bg-[#121716] text-[#10b981]"
          >
            <UploadCloud className="h-7 w-7" />
          </motion.div>

          <h2 className="text-base font-semibold text-white">
            {uploading
              ? "Processing your files..."
              : dragging
              ? "Release to Upload"
              : "Drop Files Here or Click"}
          </h2>
          <p className="mt-1 text-xs font-medium text-[#10b981]">PDF · DOCX · TXT</p>

          {uploading && (
            <div className="mt-5">
              <div className="h-2 overflow-hidden rounded-full bg-[#121716]">
                <motion.div
                  initial={{ width: "5%" }}
                  animate={{ width: `${uploadProgress}%` }}
                  className="h-full bg-[#10b981]"
                />
              </div>
            </div>
          )}
        </motion.div>

        <AnimatePresence>
          {lastBatch && (lastBatch.succeeded.length > 0 || lastBatch.duplicates.length > 0 || lastBatch.failed.length > 0) && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="rb-card space-y-2 rounded-2xl p-4 text-xs"
            >
              {lastBatch.succeeded.map((doc) => (
                <div key={doc.document_id} className="flex items-center gap-2 text-[#10b981]">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>Added <strong>{doc.filename}</strong></span>
                </div>
              ))}
              {lastBatch.duplicates.map((dup) => (
                <div key={dup.filename} className="flex items-center gap-2 text-amber-300">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>Already uploaded: <strong>{dup.filename}</strong></span>
                </div>
              ))}
              {lastBatch.failed.map((fail) => (
                <div key={fail.filename} className="flex items-center gap-2 text-rose-300">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  <span>Could not read <strong>{fail.filename}</strong></span>
                </div>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <div className="rb-card rounded-3xl p-6 lg:col-span-7">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-bold text-white">Your Files ({filteredDocs.length})</h2>
          <div className="relative w-full sm:w-64">
            <Search className="absolute top-2.5 left-3 h-4 w-4 text-[#8a9490]" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search files..."
              className="w-full rounded-full border border-white/[0.08] bg-[#050807]/80 py-1.5 pr-3 pl-9 text-sm text-white placeholder:text-[#8a9490] focus:border-[#10b981] focus:outline-none"
            />
          </div>
        </div>

        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="rb-card h-16 animate-pulse rounded-2xl" />
            ))}
          </div>
        ) : filteredDocs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-white/[0.08] p-10 text-center text-sm text-[#8a9490]">
            No documents uploaded yet.
          </div>
        ) : (
          <div className="space-y-3">
            <AnimatePresence>
              {filteredDocs.map((doc) => (
                <motion.div
                  layout
                  key={doc.document_id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, x: 20 }}
                  whileHover={{ y: -2 }}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/[0.08] bg-[#121716]/80 p-4"
                >
                  <div className="flex min-w-0 flex-1 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-[#0e1312]">
                      <FileTypeIcon fileType={doc.file_type} />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-white" title={doc.filename}>
                        {doc.filename}
                      </p>
                      <p className="text-[11px] uppercase tracking-wider text-[#8a9490]">
                        {doc.file_type}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => navigate(`/app/summaries?doc=${doc.document_id}`)}
                      className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e1312] px-3 py-1 text-xs font-semibold text-[#10b981] transition hover:border-[#10b981]/50"
                    >
                      <Wand2 className="h-3.5 w-3.5" />
                      Summarize
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete ${doc.filename}`}
                      onClick={() => handleDelete(doc)}
                      className="rounded-full p-2 text-[#8a9490] hover:bg-rose-500/20 hover:text-rose-300"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>
    </div>
  );
}
