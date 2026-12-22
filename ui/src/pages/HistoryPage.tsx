import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, MessageSquare, Pencil, Search, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useToast } from "../components/ui/ToastProvider";
import { apiClient } from "../services/apiClient";
import type { ConversationRecord } from "../types/api";

export default function HistoryPage() {
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [titleInput, setTitleInput] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<ConversationRecord | null>(null);
  const navigate = useNavigate();
  const { pushToast } = useToast();

  useEffect(() => {
    apiClient
      .listConversations()
      .then(setConversations)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleRename = async (id: string) => {
    if (!titleInput.trim()) {
      setEditingId(null);
      return;
    }
    try {
      const updated = await apiClient.renameConversation(id, titleInput.trim());
      setConversations((prev) =>
        prev.map((c) => (c.conversation_id === id ? { ...c, title: updated.title } : c))
      );
      setEditingId(null);
      pushToast({ type: "success", title: "Renamed" });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Rename failed",
        description: err instanceof Error ? err.message : "Could not rename",
      });
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiClient.deleteConversation(deleteTarget.conversation_id);
      setConversations((prev) =>
        prev.filter((c) => c.conversation_id !== deleteTarget.conversation_id)
      );
      pushToast({ type: "success", title: "Chat deleted" });
    } catch (err) {
      pushToast({
        type: "error",
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not delete",
      });
    } finally {
      setDeleteTarget(null);
    }
  };

  const filtered = conversations.filter(
    (c) =>
      c.title.toLowerCase().includes(query.toLowerCase()) ||
      (c.last_message_preview ?? "").toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6 text-white">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white sm:text-3xl">History</h1>
          <p className="mt-1 text-sm text-[#8a9490]">
            Reopen any previous conversation and continue.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="absolute top-2.5 left-3 h-4 w-4 text-[#8a9490]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search chats..."
            className="w-full rounded-full border border-white/[0.08] bg-[#0e1312] py-2 pr-3 pl-9 text-sm text-white placeholder:text-[#8a9490] focus:border-[#10b981] focus:outline-none"
          />
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="rb-card h-32 animate-pulse rounded-2xl" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rb-card rounded-2xl p-10 text-center text-sm text-[#8a9490]">
          No saved chats yet.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <AnimatePresence>
            {filtered.map((conv) => (
              <motion.div
                layout
                key={conv.conversation_id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, scale: 0.94 }}
                whileHover={{ y: -4 }}
                className="rb-card flex flex-col justify-between gap-4 rounded-3xl p-5"
              >
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/[0.08] bg-[#121716] text-[#10b981]">
                    <MessageSquare className="h-4.5 w-4.5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    {editingId === conv.conversation_id ? (
                      <input
                        value={titleInput}
                        onChange={(e) => setTitleInput(e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && handleRename(conv.conversation_id)}
                        onBlur={() => handleRename(conv.conversation_id)}
                        autoFocus
                        className="w-full rounded-lg border border-[#10b981] bg-[#050807] px-2.5 py-1 text-sm font-semibold text-white focus:outline-none"
                      />
                    ) : (
                      <h2 className="truncate font-semibold text-white">{conv.title}</h2>
                    )}
                    <p className="mt-1 line-clamp-2 text-xs text-[#8a9490]">
                      {conv.last_message_preview || "Empty chat"}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between border-t border-white/[0.08] pt-3">
                  <p className="text-[11px] text-[#8a9490]">
                    {new Date(conv.updated_at).toLocaleDateString()}
                  </p>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      aria-label="Rename conversation"
                      onClick={() => {
                        setEditingId(conv.conversation_id);
                        setTitleInput(conv.title);
                      }}
                      className="rounded-lg p-1.5 text-[#8a9490] hover:text-white"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      aria-label="Delete conversation"
                      onClick={() => setDeleteTarget(conv)}
                      className="rounded-lg p-1.5 text-[#8a9490] hover:bg-rose-500/20 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate(`/app/chat/${conv.conversation_id}`)}
                      className="inline-flex items-center gap-1 rounded-full bg-[#10b981] px-3.5 py-1.5 text-xs font-bold text-[#050807] hover:bg-[#22c55e]"
                    >
                      Continue
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      )}

      <AnimatePresence>
        {deleteTarget && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
          >
            <motion.div
              initial={{ scale: 0.94, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.94, opacity: 0 }}
              className="rb-card w-full max-w-md rounded-2xl p-6"
            >
              <h3 className="text-lg font-bold text-white">Delete Chat?</h3>
              <p className="mt-2 text-sm text-[#8a9490]">
                Delete <strong className="text-white">{deleteTarget.title}</strong> permanently?
              </p>
              <div className="mt-6 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setDeleteTarget(null)}
                  className="rounded-full border border-white/[0.08] px-4 py-2 text-xs font-semibold text-[#8a9490] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={confirmDelete}
                  className="rounded-full bg-rose-500 px-4 py-2 text-xs font-bold text-white hover:bg-rose-400"
                >
                  Delete
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
