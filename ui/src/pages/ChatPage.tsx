import { AnimatePresence, motion } from "framer-motion";
import {
  Bot,
  Check,
  CheckSquare,
  Copy,
  Download,
  FileDown,
  FileText,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  Trash2,
  UploadCloud,
  User,
  Wand2,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AIProcessingVisualizer } from "../components/chat/AIProcessingVisualizer";
import { MarkdownRenderer } from "../components/chat/MarkdownRenderer";
import { SourceCitationCards } from "../components/chat/SourceCitationCards";
import { useToast } from "../components/ui/ToastProvider";
import { useReducedMotion } from "../hooks/useReducedMotion";
import { apiClient } from "../services/apiClient";
import type {
  ConversationRecord,
  DocumentRecord,
  DocumentSummary,
  MessageRecord,
  ProcessingStage,
} from "../types/api";

const SUGGESTED_QUESTIONS = [
  "Summarize the main points of my documents.",
  "What key dates or numbers are mentioned?",
  "Compare the main ideas across the uploaded files.",
  "What important conclusions or risks appear?",
];

export default function ChatPage() {
  const { conversationId: routeConvId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const reduced = useReducedMotion();

  const [conversationId, setConversationId] = useState<string | null>(routeConvId ?? null);
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);

  // Merged Document Upload & Summarize states
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [summarizing, setSummarizing] = useState(false);
  const [summaryResult, setSummaryResult] = useState<DocumentSummary | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Chat states
  const [messages, setMessages] = useState<MessageRecord[]>([]);
  const [input, setInput] = useState("");
  const [stage, setStage] = useState<ProcessingStage>("idle");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");

  const bottomRef = useRef<HTMLDivElement>(null);
  const isProcessing = stage !== "idle" && stage !== "answer_ready" && stage !== "error";

  const loadWorkspace = useCallback(async () => {
    try {
      const [convs, docs] = await Promise.all([
        apiClient.listConversations(),
        apiClient.listDocuments(),
      ]);
      setConversations(convs);
      setDocuments(docs);

      const targetId = routeConvId || convs[0]?.conversation_id || null;
      setConversationId(targetId);
      if (targetId) {
        const msgs = await apiClient.getMessages(targetId);
        setMessages(msgs);
        const activeConv = convs.find((c) => c.conversation_id === targetId);
        if (activeConv) setTitleDraft(activeConv.title);
      } else {
        setMessages([]);
      }
    } catch {
      // handled cleanly
    }
  }, [routeConvId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: reduced ? "auto" : "smooth" });
  }, [messages, stage, summaryResult, reduced]);

  const activeConversation = conversations.find((c) => c.conversation_id === conversationId);

  const handleCreateNew = async () => {
    const conv = await apiClient.createConversation("New Conversation");
    setConversations((prev) => [conv, ...prev]);
    setConversationId(conv.conversation_id);
    setMessages([]);
    setSummaryResult(null);
    setTitleDraft(conv.title);
    navigate(`/app/chat/${conv.conversation_id}`);
  };

  const handleRename = async () => {
    if (!conversationId || !titleDraft.trim()) {
      setEditingTitle(false);
      return;
    }
    try {
      const updated = await apiClient.renameConversation(conversationId, titleDraft.trim());
      setConversations((prev) =>
        prev.map((c) => (c.conversation_id === conversationId ? { ...c, title: updated.title } : c))
      );
      setEditingTitle(false);
    } catch (err) {
      pushToast({
        type: "error",
        title: "Rename failed",
        description: err instanceof Error ? err.message : "Could not rename chat",
      });
    }
  };

  const handleFiles = async (fileList: FileList | File[]) => {
    const selected = Array.from(fileList);
    if (selected.length === 0) return;

    setUploading(true);
    setUploadProgress(5);
    try {
      const result = await apiClient.uploadDocuments(selected, (pct) =>
        setUploadProgress(Math.max(10, pct))
      );
      if (result.succeeded.length > 0) {
        pushToast({
          type: "success",
          title: `Added ${result.succeeded.length} file(s)`,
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
          title: "Could not read file",
          description: result.failed[0].reason,
        });
      }
      const docs = await apiClient.listDocuments();
      setDocuments(docs);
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
    if (event.dataTransfer.files) handleFiles(event.dataTransfer.files);
  };

  const handleDeleteDoc = async (doc: DocumentRecord) => {
    try {
      await apiClient.deleteDocument(doc.document_id);
      setDocuments((prev) => prev.filter((item) => item.document_id !== doc.document_id));
      setSelectedDocIds((prev) => prev.filter((id) => id !== doc.document_id));
      pushToast({ type: "success", title: "File removed", description: doc.filename });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not remove file",
      });
    }
  };

  const toggleDocSelection = (docId: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleSummarize = async () => {
    const targetIds =
      selectedDocIds.length > 0 ? selectedDocIds : documents.map((d) => d.document_id);
    if (targetIds.length === 0) {
      pushToast({ type: "info", title: "Upload a document first" });
      return;
    }
    setSummarizing(true);
    try {
      const res = await apiClient.summarizeDocuments(targetIds);
      setSummaryResult(res);
      pushToast({ type: "success", title: "Summary ready" });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Summarization failed",
        description: err instanceof Error ? err.message : "Could not summarize",
      });
    } finally {
      setSummarizing(false);
    }
  };

  const runStream = async (questionText: string, regenerate = false) => {
    let targetConvId = conversationId;
    if (!targetConvId) {
      const created = await apiClient.createConversation("New Conversation");
      targetConvId = created.conversation_id;
      setConversationId(targetConvId);
      navigate(`/app/chat/${targetConvId}`, { replace: true });
    }

    setStage("query_received");
    const docFilter = selectedDocIds.length > 0 ? selectedDocIds : null;

    try {
      const onEvent = (ev: import("../types/api").ChatStreamEvent) => {
        setStage(ev.stage);
        if (ev.stage === "query_received" && ev.user_message) {
          setMessages((prev) => [...prev, ev.user_message!]);
        }
        if (ev.stage === "answer_ready" && ev.assistant_message) {
          setMessages((prev) => [...prev, ev.assistant_message!]);
          window.setTimeout(() => setStage("idle"), 1200);
        }
        if (ev.stage === "error") {
          pushToast({
            type: "error",
            title: "Assistant error",
            description: ev.message || "Failed to process question.",
          });
          setStage("idle");
        }
      };

      if (regenerate) {
        await apiClient.streamRegenerate(targetConvId, { document_ids: docFilter }, onEvent);
      } else {
        await apiClient.streamChat(
          { conversation_id: targetConvId, question: questionText, document_ids: docFilter },
          onEvent
        );
      }
      const updatedConvs = await apiClient.listConversations();
      setConversations(updatedConvs);
    } catch (err) {
      setStage("idle");
      pushToast({
        type: "error",
        title: "Request failed",
        description: err instanceof Error ? err.message : "Could not reach server.",
      });
    }
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const q = input.trim();
    if (!q || isProcessing) return;
    setInput("");
    await runStream(q, false);
  };

  const handleCopy = async (msg: MessageRecord) => {
    await navigator.clipboard.writeText(msg.content);
    setCopiedId(msg.message_id);
    window.setTimeout(() => setCopiedId(null), 1600);
  };

  const handleExport = async (
    question: string,
    answer: string,
    sources: import("../types/api").SourceCitation[],
    format: "txt" | "pdf"
  ) => {
    try {
      await apiClient.exportAnswer({ question, answer, sources, format });
      pushToast({ type: "success", title: `Downloaded ${format.toUpperCase()}` });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Export failed",
        description: err instanceof Error ? err.message : "Could not export.",
      });
    }
  };

  return (
    <div className="mx-auto grid h-[calc(100vh-7.5rem)] max-w-7xl gap-4 text-white lg:grid-cols-12">
      {/* Unified Left Panel: Upload Documents + File List + 1-Click Summarize */}
      <aside className="rb-card flex flex-col justify-between gap-4 rounded-3xl p-4 lg:col-span-4">
        <div className="flex min-h-0 flex-1 flex-col gap-4">
          {/* Drag & Drop Upload Box */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={() => !uploading && fileInputRef.current?.click()}
            className={`cursor-pointer rounded-2xl border-2 border-dashed p-4 text-center transition-all ${
              dragging
                ? "border-[#22c55e] bg-[#22c55e]/10"
                : "border-white/[0.12] bg-[#050807]/60 hover:border-[#22c55e]/60"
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
            <UploadCloud className="mx-auto mb-1.5 h-6 w-6 text-[#22c55e]" />
            <p className="text-xs font-semibold text-white">
              {uploading ? `Uploading ${uploadProgress}%...` : "Drop PDF, DOCX, or TXT here"}
            </p>
            <p className="mt-0.5 text-[10px] text-[#8a9490]">or click to browse</p>
          </div>

          {/* File List */}
          <div className="flex min-h-0 flex-1 flex-col">
            <div className="mb-2 flex items-center justify-between">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#8a9490]">
                Your Files ({documents.length})
              </p>
              {selectedDocIds.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelectedDocIds([])}
                  className="text-[11px] font-medium text-[#22c55e] hover:underline"
                >
                  Clear filter
                </button>
              )}
            </div>

            {documents.length === 0 ? (
              <div className="flex flex-1 items-center justify-center rounded-2xl border border-dashed border-white/[0.08] p-4 text-center text-xs text-[#8a9490]">
                Upload files to ask questions or summarize.
              </div>
            ) : (
              <div className="flex-1 space-y-1.5 overflow-y-auto pr-1">
                {documents.map((doc) => {
                  const checked = selectedDocIds.includes(doc.document_id);
                  return (
                    <div
                      key={doc.document_id}
                      className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs transition ${
                        checked
                          ? "border-[#22c55e] bg-[#22c55e]/15 text-white"
                          : "border-white/[0.08] bg-[#121716] text-slate-200"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => toggleDocSelection(doc.document_id)}
                        className="flex min-w-0 flex-1 items-center gap-2 text-left"
                      >
                        {checked ? (
                          <CheckSquare className="h-4 w-4 shrink-0 text-[#22c55e]" />
                        ) : (
                          <Square className="h-4 w-4 shrink-0 text-[#8a9490]" />
                        )}
                        <FileText className="h-3.5 w-3.5 shrink-0 text-[#22c55e]" />
                        <span className="truncate font-medium">{doc.filename}</span>
                      </button>

                      <button
                        type="button"
                        aria-label={`Delete ${doc.filename}`}
                        onClick={() => handleDeleteDoc(doc)}
                        className="rounded p-1 text-[#8a9490] hover:bg-rose-500/20 hover:text-rose-300"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* 1-Click Summarize Button */}
          <button
            type="button"
            onClick={handleSummarize}
            disabled={documents.length === 0 || summarizing}
            className="inline-flex w-full items-center justify-center gap-2 rounded-full border border-[#22c55e]/40 bg-[#121716] px-4 py-2.5 text-xs font-bold text-[#22c55e] transition hover:bg-[#22c55e] hover:text-[#050807] disabled:opacity-45"
          >
            <Wand2 className="h-3.5 w-3.5" />
            {summarizing
              ? "Summarizing..."
              : selectedDocIds.length > 0
              ? `Summarize Selected (${selectedDocIds.length})`
              : "Summarize All Files"}
          </button>
        </div>
      </aside>

      {/* Right Main AI Chat + Summary Output Stage */}
      <div className="flex min-h-0 flex-col lg:col-span-8">
        {/* Chat Top Bar */}
        <div className="rb-card mb-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-2.5">
          <div className="flex min-w-0 items-center gap-2.5">
            <Sparkles className={`h-4 w-4 text-[#22c55e] ${isProcessing ? "animate-spin" : ""}`} />
            {editingTitle ? (
              <input
                value={titleDraft}
                onChange={(e) => setTitleDraft(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleRename()}
                onBlur={handleRename}
                autoFocus
                className="rounded-lg border border-[#22c55e] bg-[#050807] px-2.5 py-1 text-sm font-semibold text-white focus:outline-none"
              />
            ) : (
              <div className="flex items-center gap-2">
                <h1 className="truncate text-sm font-bold text-white sm:text-base">
                  {activeConversation?.title ?? "New Conversation"}
                </h1>
                {conversationId && (
                  <button
                    type="button"
                    aria-label="Rename conversation"
                    onClick={() => {
                      setTitleDraft(activeConversation?.title ?? "New Conversation");
                      setEditingTitle(true);
                    }}
                    className="rounded p-1 text-[#8a9490] hover:text-white"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={handleCreateNew}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#22c55e] px-3.5 py-1.5 text-xs font-bold text-[#050807] hover:bg-[#16a34a]"
          >
            <Plus className="h-3.5 w-3.5" />
            New Chat
          </button>
        </div>

        {/* Messages & Inline Summary Viewport with Teardown & Paste Chat Switch */}
        <AnimatePresence mode="wait">
          <motion.div
            key={conversationId ?? "new-chat"}
            initial={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.97, y: 14 }}
            animate={reduced ? { opacity: 1 } : { opacity: 1, scale: 1, y: 0 }}
            exit={reduced ? { opacity: 0 } : { opacity: 0, scale: 0.96, y: -12 }}
            transition={{ duration: reduced ? 0.1 : 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="rb-card flex-1 overflow-y-auto rounded-3xl p-4 sm:p-6"
          >
          {summaryResult && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="mb-6 rounded-2xl border border-[#22c55e]/35 bg-[#050807]/85 p-5"
            >
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#22c55e]">
                  <Wand2 className="h-3.5 w-3.5" />
                  Document Summary
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      handleExport(
                        `Summary (${summaryResult.source_filenames.join(", ")})`,
                        summaryResult.summary_text,
                        [],
                        "txt"
                      )
                    }
                    className="rounded-full border border-white/[0.08] bg-[#121716] px-2.5 py-1 text-[11px] font-semibold text-white hover:border-[#22c55e]/50"
                  >
                    TXT
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      handleExport(
                        `Summary (${summaryResult.source_filenames.join(", ")})`,
                        summaryResult.summary_text,
                        [],
                        "pdf"
                      )
                    }
                    className="rounded-full bg-[#22c55e] px-2.5 py-1 text-[11px] font-bold text-[#050807]"
                  >
                    PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => setSummaryResult(null)}
                    className="text-xs text-[#8a9490] hover:text-white"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
              <MarkdownRenderer content={summaryResult.summary_text} />
            </motion.div>
          )}

          {messages.length === 0 && !summaryResult ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-white/[0.08] bg-[#121716] text-[#22c55e]">
                <Sparkles className="h-7 w-7" />
              </div>
              <h2 className="text-xl font-bold text-white">Ask Anything About Your Documents</h2>
              <p className="mt-2 max-w-md text-sm text-[#8a9490]">
                Upload files on the left, then ask questions or click Summarize.
              </p>
              <div className="mt-6 grid w-full max-w-2xl gap-2.5 sm:grid-cols-2">
                {SUGGESTED_QUESTIONS.map((q, idx) => (
                  <motion.button
                    key={q}
                    type="button"
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: idx * 0.06 }}
                    whileHover={{ y: -3 }}
                    onClick={() => runStream(q, false)}
                    className="rb-card rounded-2xl p-3.5 text-left text-xs leading-relaxed text-slate-200"
                  >
                    {q}
                  </motion.button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-5">
              {messages.map((msg, idx) => {
                const isUser = msg.role === "user";
                const isLastAssistant = !isUser && idx === messages.length - 1;
                const prevUserQ =
                  [...messages.slice(0, idx)].reverse().find((m) => m.role === "user")?.content ??
                  "Document Question";

                return (
                  <motion.div
                    key={msg.message_id}
                    initial={{ opacity: 0, y: 14 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.28 }}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#22c55e] text-[#050807]">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3.5 sm:max-w-[78%] ${
                        isUser
                          ? "bg-[#22c55e] font-medium text-[#050807]"
                          : "border border-white/[0.08] bg-[#121716]/90 text-slate-100"
                      }`}
                    >
                      {isUser ? (
                        <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                      ) : (
                        <>
                          <MarkdownRenderer content={msg.content} />
                          <SourceCitationCards sources={msg.sources ?? []} />

                          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/[0.08] pt-2.5">
                            <button
                              type="button"
                              onClick={() => handleCopy(msg)}
                              className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e1312] px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-[#22c55e]/50"
                            >
                              {copiedId === msg.message_id ? (
                                <Check className="h-3.5 w-3.5 text-[#22c55e]" />
                              ) : (
                                <Copy className="h-3.5 w-3.5" />
                              )}
                              {copiedId === msg.message_id ? "Copied" : "Copy"}
                            </button>

                            <button
                              type="button"
                              onClick={() =>
                                handleExport(prevUserQ, msg.content, msg.sources ?? [], "txt")
                              }
                              className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e1312] px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-[#22c55e]/50"
                            >
                              <Download className="h-3.5 w-3.5" />
                              TXT
                            </button>

                            <button
                              type="button"
                              onClick={() =>
                                handleExport(prevUserQ, msg.content, msg.sources ?? [], "pdf")
                              }
                              className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e1312] px-2.5 py-1 text-[11px] font-medium text-[#22c55e] hover:border-[#22c55e]/50"
                            >
                              <FileDown className="h-3.5 w-3.5" />
                              PDF
                            </button>

                            {isLastAssistant && !isProcessing && (
                              <button
                                type="button"
                                onClick={() => runStream("", true)}
                                className="inline-flex items-center gap-1 rounded-full bg-[#22c55e] px-3 py-1 text-[11px] font-bold text-[#050807] hover:bg-[#16a34a]"
                              >
                                <RefreshCw className="h-3.5 w-3.5" />
                                Regenerate
                              </button>
                            )}
                          </div>
                        </>
                      )}
                    </div>

                    {isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-[#121716] text-white">
                        <User className="h-4 w-4" />
                      </div>
                    )}
                  </motion.div>
                );
              })}

              <AnimatePresence>
                {stage !== "idle" && <AIProcessingVisualizer stage={stage} />}
              </AnimatePresence>
              <div ref={bottomRef} />
            </div>
          )}
          </motion.div>
        </AnimatePresence>

        {/* Input Composer */}
        <form onSubmit={handleSubmit} className="mt-3">
          <div className="rb-card flex items-center gap-2 rounded-full p-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isProcessing}
              placeholder="Ask a question about your documents..."
              className="flex-1 bg-transparent px-4 py-2 text-sm text-white placeholder:text-[#8a9490] focus:outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!input.trim() || isProcessing}
              className="inline-flex items-center gap-2 rounded-full bg-[#22c55e] px-5 py-2.5 text-sm font-bold text-[#050807] transition hover:bg-[#16a34a] disabled:cursor-not-allowed disabled:opacity-45"
            >
              <Send className="h-4 w-4" />
              <span className="hidden sm:inline">{isProcessing ? "Thinking..." : "Send"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
