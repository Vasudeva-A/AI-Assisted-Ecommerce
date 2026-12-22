import { AnimatePresence, motion } from "framer-motion";
import { MessageSquare, Send, Sparkles, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { agentApi } from "../../api/agentApi";
import { useAuth } from "../../hooks/useAuth";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";
import {
  ActionProposalCard,
  CouponCardList,
  OrderCardList,
  ProductCardList,
} from "./ChatMessageCards";

const MAX_LENGTH_DEFAULT = 1000;

function mergeCards(existing = {}, incoming = {}) {
  const next = { ...existing };
  if (incoming.products?.length) {
    const seen = new Set((next.products || []).map((p) => p.slug));
    next.products = [
      ...(next.products || []),
      ...incoming.products.filter((p) => !seen.has(p.slug)),
    ];
  }
  if (incoming.orders?.length) {
    const seen = new Set((next.orders || []).map((o) => o.order_number));
    next.orders = [
      ...(next.orders || []),
      ...incoming.orders.filter((o) => !seen.has(o.order_number)),
    ];
  }
  if (incoming.coupons?.length) {
    const seen = new Set((next.coupons || []).map((c) => c.code));
    next.coupons = [...(next.coupons || []), ...incoming.coupons.filter((c) => !seen.has(c.code))];
  }
  return next;
}

export function AgentChatWidget() {
  const { user } = useAuth();
  const { refreshCart } = useCart();
  const { showToast } = useToast();

  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState({ available: true, max_message_length: MAX_LENGTH_DEFAULT });
  const [messages, setMessages] = useState([]);
  const [actionsById, setActionsById] = useState({});
  const [suggestions, setSuggestions] = useState([]);
  const [input, setInput] = useState("");
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [busyActionId, setBusyActionId] = useState(null);

  const endRef = useRef(null);
  const abortRef = useRef(null);
  const toggleBtnRef = useRef(null);
  const inputRef = useRef(null);
  const wasOpenRef = useRef(false);
  const userId = user?.id ?? null;

  const loadWidgetData = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const [statusData, historyData] = await Promise.all([
        agentApi.getStatus().catch(() => ({
          available: false,
          max_message_length: MAX_LENGTH_DEFAULT,
        })),
        agentApi.getHistory(),
      ]);
      setStatus(statusData);
      setMessages(historyData.messages || []);
      setSuggestions(historyData.suggestions || []);
      const mapped = {};
      for (const action of historyData.pending_actions || []) {
        mapped[action.id] = action;
      }
      setActionsById(mapped);
    } catch {
      setStatus((prev) => ({ ...prev, available: false }));
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    if (open) {
      loadWidgetData();
      inputRef.current?.focus();
    } else if (wasOpenRef.current) {
      toggleBtnRef.current?.focus();
    }
    wasOpenRef.current = open;
  }, [open, userId, loadWidgetData]);

  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, streaming, statusText, open]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const handleSend = async (presetText) => {
    const text = (presetText ?? input).trim();
    if (!text || streaming) return;

    const maxLen = status.max_message_length || MAX_LENGTH_DEFAULT;
    if (text.length > maxLen) {
      showToast(`Keep messages under ${maxLen} characters.`, "danger");
      return;
    }

    setInput("");
    setStreaming(true);
    setStatusText("Thinking...");

    const tempUserId = `temp-user-${Date.now()}`;
    const tempAssistantId = `temp-assistant-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: "user", content: text, metadata: {} },
      { id: tempAssistantId, role: "assistant", content: "", metadata: { cards: {} } },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await agentApi.streamChat(
        text,
        {
          meta: (data) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === tempUserId ? { ...m, id: data.user_message_id } : m))
            );
          },
          status: (data) => {
            setStatusText(data.message || "Working...");
          },
          cards: (cards) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? {
                      ...m,
                      metadata: {
                        ...m.metadata,
                        cards: mergeCards(m.metadata?.cards, cards),
                      },
                    }
                  : m
              )
            );
          },
          action_proposal: (action) => {
            setActionsById((prev) => ({ ...prev, [action.id]: action }));
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? {
                      ...m,
                      metadata: {
                        ...m.metadata,
                        action_ids: [...(m.metadata?.action_ids || []), action.id],
                      },
                    }
                  : m
              )
            );
          },
          token: (data) => {
            setStatusText("");
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: `${m.content}${data.text}` } : m
              )
            );
          },
          error: (data) => {
            setStatusText("");
            if (data.message) {
              setStatus((prev) => ({ ...prev, available: false }));
            }
          },
          done: (data) => {
            setStatusText("");
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? {
                      ...m,
                      id: data.assistant_message_id || tempAssistantId,
                      metadata: {
                        ...m.metadata,
                        fallback: data.fallback,
                        elapsed_ms: data.elapsed_ms,
                      },
                    }
                  : m
              )
            );
          },
        },
        controller.signal
      );
    } catch (err) {
      if (err.name === "AbortError") return;
      const fallback = err.message || "Could not reach the assistant right now.";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === tempAssistantId
            ? { ...m, content: fallback, metadata: { ...m.metadata, fallback: true } }
            : m
        )
      );
    } finally {
      abortRef.current = null;
      setStreaming(false);
      setStatusText("");
    }
  };

  const handleClear = async () => {
    if (streaming) return;
    try {
      await agentApi.clearHistory();
      setMessages([]);
      setActionsById({});
      showToast("Chat history cleared.", "info");
    } catch {
      showToast("Could not clear chat history.", "danger");
    }
  };

  const handleConfirmAction = async (actionId) => {
    setBusyActionId(actionId);
    try {
      const res = await agentApi.confirmAction(actionId);
      setActionsById((prev) => ({ ...prev, [actionId]: res.action }));
      if (res.action.action_type === "add_to_cart") {
        await refreshCart();
      }
      showToast(res.action.result_summary || "Action confirmed.", "success");
    } catch (err) {
      showToast(err.message || "Could not confirm action.", "danger");
      await loadWidgetData();
    } finally {
      setBusyActionId(null);
    }
  };

  const handleCancelAction = async (actionId) => {
    setBusyActionId(actionId);
    try {
      const res = await agentApi.cancelAction(actionId);
      setActionsById((prev) => ({ ...prev, [actionId]: res.action }));
      showToast("Action cancelled.", "info");
    } catch (err) {
      showToast(err.message || "Could not cancel action.", "danger");
    } finally {
      setBusyActionId(null);
    }
  };

  const maxLen = status.max_message_length || MAX_LENGTH_DEFAULT;

  return (
    <>
      <button
        ref={toggleBtnRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={open ? "Close shopping assistant" : "Open shopping assistant"}
        aria-expanded={open}
        className="fixed bottom-4 right-4 z-40 inline-flex h-12 items-center gap-2 rounded-full bg-accent px-4 text-sm font-medium text-accent-ink shadow-lg transition-transform hover:bg-accent-hover focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 sm:bottom-6 sm:right-6"
      >
        {open ? <X className="h-5 w-5" /> : <MessageSquare className="h-5 w-5" />}
        <span className="hidden sm:inline">{open ? "Close" : "Ask AI"}</span>
      </button>

      <AnimatePresence>
        {open && (
          <motion.section
            initial={{ opacity: 0, y: 16, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.98 }}
            transition={{ duration: 0.18 }}
            aria-label="AI shopping assistant"
            className="fixed bottom-20 left-3 right-3 z-40 flex h-[min(34rem,calc(100vh-7rem))] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl sm:left-auto sm:right-6 sm:w-96"
          >
            <div className="flex items-center justify-between border-b border-line bg-surface-muted px-4 py-3">
              <div className="flex min-w-0 items-center gap-2">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-accent">
                  <Sparkles className="h-4 w-4" />
                </span>
                <div className="min-w-0">
                  <h2 className="truncate text-sm font-semibold text-ink">Shopping Assistant</h2>
                  <p className="truncate text-[11px] text-ink-muted">
                    {user ? "Catalog, orders, cart & policies" : "Catalog & store policies"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={handleClear}
                  disabled={streaming || !messages.length}
                  aria-label="Clear chat history"
                  className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg text-ink-muted transition-colors hover:bg-surface hover:text-danger disabled:opacity-40"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close assistant panel"
                  className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg text-ink-muted transition-colors hover:bg-surface hover:text-ink"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            {!status.available && (
              <div className="border-b border-warning/30 bg-warning-soft px-4 py-2 text-xs text-warning">
                The local AI assistant appears offline. You can still browse and shop normally.
              </div>
            )}

            <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
              {loadingHistory ? (
                <p className="text-center text-xs text-ink-muted">Loading conversation...</p>
              ) : messages.length === 0 ? (
                <div className="space-y-3 py-4">
                  <p className="text-xs text-ink-muted">
                    Ask in English or Tanglish about products, prices, policies
                    {user ? ", your orders, cart, coupons, or wishlist." : "."}
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {suggestions.map((item) => (
                      <button
                        key={item}
                        type="button"
                        onClick={() => handleSend(item)}
                        disabled={streaming}
                        className="rounded-full border border-line bg-surface-muted px-3 py-1.5 text-left text-xs text-ink transition-colors hover:border-accent hover:text-accent"
                      >
                        {item}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((message) => {
                  const isUser = message.role === "user";
                  const cards = message.metadata?.cards || {};
                  const actionIds = message.metadata?.action_ids || [];
                  return (
                    <div
                      key={message.id}
                      className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
                    >
                      <div
                        className={`max-w-[88%] whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-xs leading-relaxed ${
                          isUser
                            ? "bg-accent text-accent-ink"
                            : "border border-line bg-surface-muted text-ink"
                        }`}
                      >
                        {message.content ||
                          (streaming && !isUser ? statusText || "Thinking..." : "")}
                      </div>
                      {!isUser && (
                        <div className="w-[92%]">
                          <ProductCardList
                            products={cards.products}
                            onNavigate={() => setOpen(false)}
                          />
                          <OrderCardList orders={cards.orders} onNavigate={() => setOpen(false)} />
                          <CouponCardList coupons={cards.coupons} />
                          {actionIds.map((id) =>
                            actionsById[id] ? (
                              <ActionProposalCard
                                key={id}
                                action={actionsById[id]}
                                busy={busyActionId === id}
                                onConfirm={handleConfirmAction}
                                onCancel={handleCancelAction}
                              />
                            ) : null
                          )}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
              {streaming && statusText && (
                <p className="text-[11px] italic text-ink-subtle">{statusText}...</p>
              )}
              <div ref={endRef} />
            </div>

            <form
              onSubmit={(event) => {
                event.preventDefault();
                handleSend();
              }}
              className="border-t border-line bg-surface p-3"
            >
              <div className="flex items-end gap-2">
                <textarea
                  ref={inputRef}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      handleSend();
                    }
                  }}
                  rows={1}
                  maxLength={maxLen}
                  placeholder="Ask about products or orders..."
                  aria-label="Message shopping assistant"
                  className="max-h-24 min-h-10 flex-1 resize-none rounded-xl border border-line bg-canvas px-3 py-2.5 text-xs text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={streaming || !input.trim()}
                  aria-label="Send message"
                  className="inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-xl bg-accent text-accent-ink transition-colors hover:bg-accent-hover disabled:opacity-40"
                >
                  <Send className="h-4 w-4" />
                </button>
              </div>
              <div className="mt-1 flex items-center justify-between text-[10px] text-ink-subtle">
                <span>AI uses live store tools. Verify before checkout.</span>
                <span>
                  {input.length}/{maxLen}
                </span>
              </div>
            </form>
          </motion.section>
        )}
      </AnimatePresence>
    </>
  );
}
