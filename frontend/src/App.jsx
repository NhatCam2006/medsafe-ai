import React, { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  ArrowUp,
  BookOpen,
  Check,
  Loader2,
  Menu,
  Pill,
  Plus,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { analyzeDrugs, resolveFromText, verifyGoogleToken } from "./api.js";

const STORAGE_PREFIX = "medsafe_sessions_v1";
const USER_STORAGE_KEY = "medsafe_google_user_v1";
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";

function getSessionKey(user) {
  return user?.sub ? `${STORAGE_PREFIX}_${user.sub}` : `${STORAGE_PREFIX}_guest`;
}

function loadSessions(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return [makeSession()];
}

const STATUS_LABELS = {
  exact: "EXACT",
  ambiguous: "BIẾN THỂ",
  suggestion: "Ý BẠN LÀ",
  not_found: "KHÔNG RÕ",
};

function makeSession(title = "Phiên kiểm tra mới") {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title,
    messages: [],
    createdAt: Date.now(),
  };
}

function getVerdict(analysis) {
  const hasMajor = analysis.interactions.some((i) => i.level === "Major");
  const hasDup = analysis.duplicate_ingredients.length > 0;
  if (hasMajor || hasDup) {
    return {
      solid: true,
      label: "Cần thận trọng cao — phát hiện trùng hoạt chất hoặc tương tác nghiêm trọng",
    };
  }
  const hasOther =
    analysis.interactions.length > 0 ||
    analysis.herbal_warnings.length > 0 ||
    analysis.unmapped_warnings.length > 0;
  if (hasOther) {
    return {
      solid: false,
      label: "Cần lưu ý — có tương tác hoặc thuốc chưa đủ dữ liệu",
    };
  }
  return {
    solid: false,
    label: "Chưa ghi nhận tương tác trong DDInter 2.0",
  };
}

export default function App() {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem(USER_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [authError, setAuthError] = useState("");
  const [sessions, setSessions] = useState(() => loadSessions(getSessionKey(user)));
  const [activeId, setActiveId] = useState(() => sessions[0]?.id || "");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const threadEndRef = useRef(null);
  const abortRef = useRef(null);
  const googleBtnRef = useRef(null);

  const activeSession = sessions.find((s) => s.id === activeId) || sessions[0];

  useEffect(() => {
    try {
      localStorage.setItem(getSessionKey(user), JSON.stringify(sessions.slice(0, 20)));
    } catch {
      // ignore quota errors
    }
  }, [sessions, user]);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || user || !googleBtnRef.current) return;
    let cancelled = false;
    const initBtn = () => {
      if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return;
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: async (resp) => {
          if (!resp?.credential) return;
          setAuthError("");
          try {
            const verified = await verifyGoogleToken(resp.credential);
            localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(verified));
            setUser(verified);
            const nextSessions = loadSessions(getSessionKey(verified));
            setSessions(nextSessions);
            setActiveId(nextSessions[0]?.id || "");
          } catch (err) {
            setAuthError(err.message || "Đăng nhập Google thất bại.");
          }
        },
      });
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "medium",
        width: 216,
      });
    };
    initBtn();
    const timer = setInterval(() => {
      if (window.google?.accounts?.id) {
        initBtn();
        clearInterval(timer);
      }
    }, 300);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [user]);

  function handleLogout() {
    localStorage.removeItem(USER_STORAGE_KEY);
    if (window.google?.accounts?.id) {
      window.google.accounts.id.disableAutoSelect();
    }
    setUser(null);
    setAuthError("");
    const guestSessions = loadSessions(getSessionKey(null));
    setSessions(guestSessions);
    setActiveId(guestSessions[0]?.id || "");
  }

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeSession?.messages.length, busy]);

  function updateSession(sessionId, updater) {
    setSessions((prev) =>
      prev.map((s) => (s.id === sessionId ? updater(s) : s))
    );
  }

  function handleNewSession() {
    const fresh = makeSession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setInput("");
    setSidebarOpen(false);
  }

  function handleDeleteSession(e, id) {
    e.stopPropagation();
    setSessions((prev) => {
      const next = prev.filter((s) => s.id !== id);
      if (next.length === 0) {
        const fresh = makeSession();
        setActiveId(fresh.id);
        return [fresh];
      }
      if (activeId === id) setActiveId(next[0].id);
      return next;
    });
  }

  function handleStop() {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setBusy(false);
    setBusyLabel("");
  }

  async function handleSubmitText(rawText) {
    const text = (rawText ?? input).trim();
    if (!text || busy) return;

    const targetId = activeSession.id;
    const isFirst = activeSession.messages.length === 0;
    const nextTitle = isFirst
      ? text.length > 42
        ? `${text.slice(0, 42)}...`
        : text
      : activeSession.title;

    const userMsg = {
      id: `u-${Date.now()}`,
      role: "user",
      rawText: text,
    };

    updateSession(targetId, (s) => ({
      ...s,
      title: nextTitle,
      messages: [...s.messages, userMsg],
    }));
    setInput("");
    setBusy(true);
    setBusyLabel("Đang trích xuất & tìm thuốc...");
    setSidebarOpen(false);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const data = await resolveFromText(text, controller.signal);
      if (!data.results || data.results.length === 0) {
        updateSession(targetId, (s) => ({
          ...s,
          messages: [
            ...s.messages,
            {
              id: `e-${Date.now()}`,
              role: "error",
              text: "Chưa nhận diện được tên thuốc nào trong câu vừa nhập. Hãy thử ghi rõ tên thuốc (ví dụ: \"Sáng uống Panadol Extra với Warfarin\").",
            },
          ],
        }));
        return;
      }

      const defaults = {};
      data.results.forEach((item, idx) => {
        if (item.candidates && item.candidates.length > 0) {
          defaults[idx] = item.candidates[0].id;
        }
      });

      const resolveMsg = {
        id: `r-${Date.now()}`,
        role: "resolve",
        results: data.results,
        extractMode: data.extract_mode,
        extractedQueries: data.extracted_queries || [],
        selectedIds: defaults,
        confirmed: false,
      };

      updateSession(targetId, (s) => ({
        ...s,
        messages: [...s.messages, resolveMsg],
      }));
    } catch (err) {
      if (err.name !== "AbortError") {
        updateSession(targetId, (s) => ({
          ...s,
          messages: [
            ...s.messages,
            {
              id: `e-${Date.now()}`,
              role: "error",
              text: err.message || "Không thể kết nối máy chủ kiểm tra thuốc.",
            },
          ],
        }));
      }
    } finally {
      abortRef.current = null;
      setBusy(false);
      setBusyLabel("");
    }
  }

  function handleSelectCandidate(msgId, queryIdx, candId) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) =>
        m.id === msgId
          ? { ...m, selectedIds: { ...m.selectedIds, [queryIdx]: candId } }
          : m
      ),
    }));
  }

  function handleReopenResolve(msgId) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) =>
        m.id === msgId ? { ...m, confirmed: false } : m
      ),
    }));
  }

  async function handleConfirmAnalyze(msg) {
    if (busy) return;
    const ids = Object.values(msg.selectedIds || {}).filter(Boolean);
    if (ids.length === 0) return;

    const targetId = activeSession.id;
    updateSession(targetId, (s) => ({
      ...s,
      messages: s.messages.map((m) =>
        m.id === msg.id ? { ...m, confirmed: true } : m
      ),
    }));
    setBusy(true);
    setBusyLabel("Đang phân tích tương tác...");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const data = await analyzeDrugs(ids, true, controller.signal);
      const analysisMsg = {
        id: `a-${Date.now()}`,
        role: "analysis",
        data,
      };
      updateSession(targetId, (s) => ({
        ...s,
        messages: [...s.messages, analysisMsg],
      }));
    } catch (err) {
      if (err.name === "AbortError") {
        updateSession(targetId, (s) => ({
          ...s,
          messages: s.messages.map((m) =>
            m.id === msg.id ? { ...m, confirmed: false } : m
          ),
        }));
      } else {
        updateSession(targetId, (s) => ({
          ...s,
          messages: [
            ...s.messages,
            {
              id: `e-${Date.now()}`,
              role: "error",
              text: err.message || "Lỗi khi phân tích tương tác thuốc.",
            },
          ],
        }));
      }
    } finally {
      abortRef.current = null;
      setBusy(false);
      setBusyLabel("");
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmitText();
    }
  }

  return (
    <div className="app-shell">
      {sidebarOpen && (
        <div className="sidebar-backdrop" onClick={() => setSidebarOpen(false)} />
      )}

      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-top">
          <div className="brand">
            <div className="brand-mark">
              <Pill size={12} strokeWidth={1.5} />
            </div>
            <span className="brand-name">MedSafe</span>
          </div>
          <button
            className="icon-btn mobile-only"
            type="button"
            aria-label="Đóng menu"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={16} strokeWidth={1.5} />
          </button>
        </div>

        <button className="new-chat-btn" type="button" onClick={handleNewSession}>
          <Plus size={14} strokeWidth={1.5} />
          Phiên mới
        </button>

        <div className="sidebar-scroll">
          <div className="sidebar-label">Lịch sử</div>
          <div className="sidebar-list">
            {sessions.map((s) => (
              <div
                key={s.id}
                role="button"
                tabIndex={0}
                className={`sidebar-item ${s.id === activeSession.id ? "active" : ""}`}
                onClick={() => {
                  setActiveId(s.id);
                  setSidebarOpen(false);
                }}
                onKeyDown={(e) => e.key === "Enter" && setActiveId(s.id)}
              >
                <span className="sidebar-item-text">{s.title}</span>
                <span
                  className="sidebar-item-del"
                  title="Xóa phiên"
                  onClick={(e) => handleDeleteSession(e, s.id)}
                >
                  <Trash2 size={14} strokeWidth={1.5} />
                </span>
              </div>
            ))}
          </div>
        </div>

        <div style={{ padding: "12px", borderTop: "1px solid rgba(255,255,255,0.08)" }}>
          {user ? (
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              {user.picture && (
                <img
                  src={user.picture}
                  alt={user.name}
                  style={{ width: 28, height: 28, borderRadius: "50%", objectFit: "cover" }}
                />
              )}
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 12, fontWeight: 500, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                  {user.name}
                </div>
                <div style={{ fontSize: 11, opacity: 0.6, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                  {user.email}
                </div>
              </div>
              <button
                type="button"
                className="btn-link"
                onClick={handleLogout}
                style={{ fontSize: 11, flexShrink: 0 }}
              >
                Thoát
              </button>
            </div>
          ) : GOOGLE_CLIENT_ID ? (
            <div>
              <div ref={googleBtnRef} />
              {authError && (
                <div style={{ fontSize: 11, color: "#f87171", marginTop: 6 }}>
                  {authError}
                </div>
              )}
            </div>
          ) : (
            <div style={{ fontSize: 11, opacity: 0.55 }}>
              Chế độ khách (chưa cấu hình Google Login)
            </div>
          )}
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="icon-btn mobile-only"
              type="button"
              aria-label="Mở menu"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu size={16} strokeWidth={1.5} />
            </button>
            <div className="topbar-title">{activeSession.title}</div>
          </div>
        </header>

        <div className="thread-scroll">
          <div className="thread-inner">
            {activeSession.messages.length === 0 && (
              <div className="empty-state">
                <h1>Kiểm tra an toàn dùng thuốc</h1>
                <p>
                  Nhập danh sách thuốc hoặc mô tả tự nhiên bằng tiếng Việt (ví dụ: &ldquo;sáng uống 2 viên Panadol Extra với Warfarin&rdquo;). Hệ thống tự tách tên thuốc, kiểm tra trùng hoạt chất và tương tác cặp.
                </p>
              </div>
            )}

            {activeSession.messages.map((msg) => {
              if (msg.role === "user") {
                return (
                  <div key={msg.id} className="msg-user-wrap">
                    <div className="msg-user-bubble">
                      {msg.rawText ? (
                        <span>{msg.rawText}</span>
                      ) : (
                        (msg.queries || []).map((q, i) => (
                          <span key={i} className="drug-chip">
                            {q}
                          </span>
                        ))
                      )}
                    </div>
                  </div>
                );
              }

              if (msg.role === "error") {
                return (
                  <div key={msg.id} className="verdict solid">
                    <div className="verdict-left">{msg.text}</div>
                  </div>
                );
              }

              if (msg.role === "resolve") {
                const selectedCount = Object.values(msg.selectedIds || {}).filter(Boolean).length;
                return (
                  <div key={msg.id} className="msg-assistant">
                    <div className="section-bar">
                      <span className="section-kicker">01 // Xác nhận thuốc</span>
                      <span className="section-rule" />
                      <span className="section-meta mono">
                        {msg.extractMode === "groq" ? "AI TRÍCH XUẤT · " : ""}
                        {selectedCount} ĐÃ CHỌN
                      </span>
                    </div>

                    {msg.confirmed ? (
                      <div className="hairline-panel">
                        <div className="card-actions" style={{ marginTop: 0 }}>
                          <span className="resolve-msg" style={{ marginBottom: 0 }}>
                            Đã xác nhận <span className="mono">{selectedCount}</span> thuốc để phân tích
                          </span>
                          <button
                            type="button"
                            className="btn-link"
                            onClick={() => handleReopenResolve(msg.id)}
                          >
                            Đổi lựa chọn
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="hairline-panel">
                        <div className="resolve-list">
                          {msg.results.map((item, qIdx) => (
                            <div key={qIdx} className="resolve-block">
                              <div className="resolve-block-head">
                                <span className="resolve-query">"{item.query}"</span>
                                <span
                                  className={`tag ${
                                    item.status === "exact"
                                      ? "tag-quiet"
                                      : item.status === "not_found"
                                      ? "tag-solid"
                                      : "tag-outline"
                                  }`}
                                >
                                  {STATUS_LABELS[item.status] || item.status}
                                </span>
                              </div>
                              <div className="resolve-msg">{item.message}</div>

                              <div className="cand-list">
                                {item.candidates.map((cand) => {
                                  const isSelected = msg.selectedIds?.[qIdx] === cand.id;
                                  return (
                                    <label
                                      key={cand.id}
                                      className={`cand-row ${isSelected ? "selected" : ""}`}
                                    >
                                      <input
                                        type="radio"
                                        name={`${msg.id}-${qIdx}`}
                                        checked={isSelected}
                                        onChange={() =>
                                          handleSelectCandidate(msg.id, qIdx, cand.id)
                                        }
                                      />
                                      <div style={{ flex: 1, minWidth: 0 }}>
                                        <div className="cand-title">
                                          <span>{cand.ten_thuoc_short}</span>
                                          {cand.is_herbal && (
                                            <span className="tag tag-outline">Đông dược</span>
                                          )}
                                          {cand.is_het_han && (
                                            <span className="tag tag-quiet">Hết hạn SĐK</span>
                                          )}
                                        </div>
                                        <div className="cand-sub">
                                          {cand.hoat_chat_raw || "Không rõ hoạt chất"}
                                          {cand.ham_luong ? ` · ${cand.ham_luong}` : ""}
                                        </div>
                                      </div>
                                    </label>
                                  );
                                })}
                              </div>
                            </div>
                          ))}
                        </div>

                        <div className="card-actions">
                          <span className="resolve-msg mono" style={{ marginBottom: 0 }}>
                            ĐÃ CHỌN {selectedCount} THUỐC
                          </span>
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={busy || selectedCount === 0}
                            onClick={() => handleConfirmAnalyze(msg)}
                          >
                            <Check size={14} strokeWidth={1.5} />
                            {busy ? "Đang phân tích..." : "Xác nhận & Phân tích"}
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              }

              if (msg.role === "analysis") {
                const a = msg.data;
                const verdict = getVerdict(a);
                const missingCount = a.herbal_warnings.length + a.unmapped_warnings.length;

                return (
                  <div key={msg.id} className="msg-assistant">
                    <div className="section-bar">
                      <span className="section-kicker">02 // Kết quả phân tích</span>
                      <span className="section-rule" />
                      <span className="section-meta">{a.ai_note || a.ai_mode}</span>
                    </div>

                    <div className={`verdict ${verdict.solid ? "solid" : ""}`}>
                      <div className="verdict-left">{verdict.label}</div>
                      <div className="verdict-meta">
                        {a.selected_drugs.length} THUỐC · {a.duplicate_ingredients.length} TRÙNG ·{" "}
                        {a.interactions.length} TƯƠNG TÁC · {missingCount} THIẾU DỮ LIỆU
                      </div>
                    </div>

                    {(a.duplicate_ingredients.length > 0 ||
                      a.interactions.length > 0 ||
                      missingCount > 0) && (
                      <div className="findings-block">
                        {a.duplicate_ingredients.map((d, i) => (
                          <div key={`dup-${i}`} className="finding-row">
                            <div className="finding-row-head">
                              <span className="tag tag-solid">TRÙNG HOẠT CHẤT</span>
                              <span className="mono">{d.ingredient}</span>
                            </div>
                            <div className="finding-row-sub">
                              Có mặt trong: {d.drugs.join(", ")}
                            </div>
                          </div>
                        ))}

                        {a.interactions.map((it, i) => {
                          const tagCls =
                            it.level === "Major"
                              ? "tag-solid"
                              : it.level === "Moderate"
                              ? "tag-outline"
                              : "tag-quiet";
                          return (
                            <div key={`ddi-${i}`} className="finding-row">
                              <div className="finding-row-head">
                                <span className={`tag ${tagCls}`}>{it.level}</span>
                                <span>
                                  {it.drug_a_vn} + {it.drug_b_vn}
                                </span>
                                <span className="tag tag-quiet">
                                  {it.ingredient_a} × {it.ingredient_b}
                                </span>
                                {it.level === "Unknown" && it.ml_pred_level && (
                                  <span className="tag tag-ml">
                                    ML THAM KHẢO: {it.ml_pred_level.toUpperCase()} ·{" "}
                                    {Math.round((it.ml_confidence || 0) * 100)}%
                                  </span>
                                )}
                              </div>
                              <div className="finding-row-sub">
                                {it.level_vi}
                                {it.level === "Unknown" && it.ml_pred_level && (
                                  <div>
                                    Ước lượng tham khảo từ mô hình {it.ml_model || "LightGBM"} (chưa xác nhận lâm sàng).
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}

                        {[...a.herbal_warnings, ...a.unmapped_warnings].map((w, i) => (
                          <div key={`warn-${i}`} className="finding-row">
                            <div className="finding-row-head">
                              <span className="tag tag-outline">THIẾU DỮ LIỆU</span>
                            </div>
                            <div className="finding-row-sub">{w}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="section-bar">
                      <span className="section-kicker">03 // Diễn giải tiếng Việt</span>
                      <span className="section-rule" />
                      <span className="section-meta">{a.ai_mode}</span>
                    </div>

                    <div className="md-prose">
                      <ReactMarkdown>{a.explanation}</ReactMarkdown>
                    </div>

                    {a.evidence.length > 0 && (
                      <details className="evidence-drawer">
                        <summary>
                          <BookOpen size={14} strokeWidth={1.5} />
                          Dẫn chứng y khoa ({a.evidence.length} nguồn)
                        </summary>
                        <div className="evidence-body">
                          {a.evidence.map((ev, i) => (
                            <div key={i} className="evidence-item">
                              <div className="evidence-item-head">
                                <span className="tag tag-quiet">{ev.source}</span>
                                <span>{ev.ingredient}</span>
                                <span className="section-meta">{ev.section}</span>
                              </div>
                              <div>{ev.snippet}</div>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                );
              }

              return null;
            })}
            {busy && (
              <div className="busy-pill-card">
                <svg className="cap-svg" viewBox="0 0 280 90" aria-hidden="true">
                  <defs>
                    <linearGradient id="silverGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#e2e8f0" />
                      <stop offset="55%" stopColor="#cbd5e1" />
                      <stop offset="100%" stopColor="#94a3b8" />
                    </linearGradient>
                    <linearGradient id="cyanGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#2dd4bf" />
                      <stop offset="55%" stopColor="#0d9488" />
                      <stop offset="100%" stopColor="#0f766e" />
                    </linearGradient>
                  </defs>
                  <g className="p1-keep">
                    <path d="M56,33 H36 A12,12 0 0,0 36,57 H56 Z" fill="url(#silverGrad)" />
                    <path d="M54,36 H37 A9,9 0 0,0 31,39" fill="none" stroke="rgba(255,255,255,0.75)" strokeWidth="1.2" strokeLinecap="round" />
                  </g>
                  <g className="p1-drop">
                    <path d="M56,33 H76 A12,12 0 0,1 76,57 H56 Z" fill="rgba(148,163,184,0.22)" stroke="#64748b" strokeWidth="1.1" />
                  </g>
                  <g className="p2-drop">
                    <path d="M224,33 H204 A12,12 0 0,0 204,57 H224 Z" fill="rgba(15,118,110,0.14)" stroke="#0f766e" strokeWidth="1.1" />
                  </g>
                  <g className="p2-keep">
                    <path d="M224,33 H244 A12,12 0 0,1 244,57 H224 Z" fill="url(#cyanGrad)" />
                    <path d="M226,36 H243 A9,9 0 0,1 249,39" fill="none" stroke="rgba(255,255,255,0.6)" strokeWidth="1.2" strokeLinecap="round" />
                  </g>
                  <circle className="ring-1" cx="140" cy="45" r="18" fill="none" stroke="#0f766e" strokeWidth="1.2" />
                  <circle className="ring-2" cx="140" cy="45" r="22" fill="none" stroke="#14b8a6" strokeWidth="0.9" />
                  <line className="seam-flash" x1="140" y1="24" x2="140" y2="66" stroke="#0f766e" strokeWidth="1.5" />
                  <circle className="spark-top" cx="140" cy="24" r="1.6" fill="#0f766e" />
                  <circle className="spark-bot" cx="140" cy="66" r="1.6" fill="#0f766e" />
                </svg>
                <div className="busy-pill-label">{busyLabel || "Đang xử lý..."}</div>
              </div>
            )}
            <div ref={threadEndRef} />
          </div>
        </div>

        <div className="composer-wrap">
          <div className="composer-box">
            <textarea
              rows={1}
              value={input}
              disabled={busy}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                busy
                  ? "Đang xử lý yêu cầu — bấm Dừng để hủy..."
                  : "Nhập tên thuốc hoặc câu tự nhiên (VD: sáng uống Panadol Extra với Warfarin)..."
              }
            />
            <div className="composer-bar">
              <span className="composer-hint">
                {busy ? (
                  <>
                    <Loader2 size={12} strokeWidth={1.5} className="spin" />
                    <span>{busyLabel || "Đang xử lý..."}</span>
                  </>
                ) : (
                  <>
                    <span className="keycap">ENTER</span> gửi ·{" "}
                    <span className="keycap">SHIFT</span> + <span className="keycap">ENTER</span> xuống dòng
                  </>
                )}
              </span>
              {busy ? (
                <button
                  type="button"
                  className="send-btn"
                  aria-label="Dừng xử lý"
                  title="Dừng"
                  onClick={handleStop}
                >
                  <Square size={12} fill="currentColor" strokeWidth={1.5} />
                </button>
              ) : (
                <button
                  type="button"
                  className="send-btn"
                  aria-label="Gửi danh sách thuốc"
                  disabled={!input.trim()}
                  onClick={() => handleSubmitText()}
                >
                  <ArrowUp size={16} strokeWidth={1.5} />
                </button>
              )}
            </div>
          </div>
          <div className="disclaimer">
            Thông tin chỉ mang tính tham khảo — không chẩn đoán, không kê đơn, hãy hỏi bác sĩ hoặc dược sĩ trước khi thay đổi thuốc.
          </div>
        </div>
      </main>
    </div>
  );
}
