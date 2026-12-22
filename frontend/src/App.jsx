import React, { useCallback, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  ArrowUp,
  BookOpen,
  Check,
  Copy,
  Download,
  Loader2,
  LogOut,
  Menu,
  Pencil,
  Pill,
  Plus,
  Printer,
  RefreshCw,
  Search,
  Settings,
  Square,
  Trash2,
  Upload,
  User,
  X,
} from "lucide-react";
import {
  analyzeDrugs,
  getHealth,
  resolveDrugs,
  resolveFromText,
  verifyGoogleToken,
} from "./api.js";

const STORAGE_PREFIX = "medsafe_sessions_v1";
const SETTINGS_PREFIX = "medsafe_settings_v1";
const USER_STORAGE_KEY = "medsafe_google_user_v1";
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
const MAX_SESSIONS = 50;
const MAX_TEXT_LENGTH = 2000;
const MAX_DRUGS = 20;

const DEFAULT_SETTINGS = {
  includeAi: true,
};

const STARTER_EXAMPLES = [
  {
    title: "Kiểm tra trùng hoạt chất",
    sub: "Panadol Extra + Efferalgan",
    text: "Sáng uống Panadol Extra, chiều uống thêm Efferalgan 500mg",
  },
  {
    title: "Tương tác tim mạch & giảm đau",
    sub: "Warfarin + Aspirin",
    text: "Đang uống Warfarin mỗi ngày, nay đau đầu uống thêm Aspirin 81mg",
  },
  {
    title: "Thuốc Tây kết hợp Đông dược",
    sub: "Hoạt huyết nhất nhất + Panadol",
    text: "Uống Hoạt huyết nhất nhất với Panadol cùng lúc có sao không?",
  },
];

function getSessionKey(user) {
  return user?.sub ? `${STORAGE_PREFIX}_${user.sub}` : `${STORAGE_PREFIX}_guest`;
}

function getSettingsKey(user) {
  return user?.sub ? `${SETTINGS_PREFIX}_${user.sub}` : `${SETTINGS_PREFIX}_guest`;
}

function isValidSession(s) {
  return (
    s &&
    typeof s === "object" &&
    typeof s.id === "string" &&
    typeof s.title === "string" &&
    Array.isArray(s.messages)
  );
}

function loadSessions(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        const valid = parsed.filter(isValidSession);
        if (valid.length > 0) return valid;
      }
    }
  } catch {
    // ignore storage errors
  }
  return [makeSession()];
}

function loadSettings(key) {
  try {
    const raw = localStorage.getItem(key);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {
        return {
          ...DEFAULT_SETTINGS,
          includeAi:
            typeof parsed.includeAi === "boolean"
              ? parsed.includeAi
              : DEFAULT_SETTINGS.includeAi,
        };
      }
    }
  } catch {
    // ignore storage errors
  }
  return { ...DEFAULT_SETTINGS };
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

function getActiveSelectedIds(msg) {
  const skipped = msg.skippedIndices || {};
  const ids = [];
  (msg.results || []).forEach((_, idx) => {
    if (!skipped[idx] && msg.selectedIds?.[idx]) {
      ids.push(msg.selectedIds[idx]);
    }
  });
  return ids;
}

function formatAnalysisForCopy(a) {
  const verdict = getVerdict(a);
  const lines = [
    `# Kết quả kiểm tra MedSafe AI`,
    `Kết luận: ${verdict.label}`,
    "",
    `## Thuốc đã chọn (${a.selected_drugs.length})`,
    ...a.selected_drugs.map(
      (d) =>
        `- ${d.ten_thuoc_short}${d.hoat_chat_raw ? ` (${d.hoat_chat_raw})` : ""}${
          d.ham_luong ? ` — ${d.ham_luong}` : ""
        }`
    ),
  ];

  if (a.duplicate_ingredients.length > 0) {
    lines.push("", "## Trùng hoạt chất");
    a.duplicate_ingredients.forEach((d) => {
      lines.push(`- ${d.ingredient}: ${d.drugs.join(", ")}`);
    });
  }

  if (a.interactions.length > 0) {
    lines.push("", "## Tương tác thuốc");
    a.interactions.forEach((it) => {
      const ml =
        it.level === "Unknown" && it.ml_pred_level
          ? ` [ML tham khảo: ${it.ml_pred_level} ${Math.round((it.ml_confidence || 0) * 100)}%]`
          : "";
      lines.push(
        `- [${it.level}] ${it.drug_a_vn} + ${it.drug_b_vn} (${it.ingredient_a} × ${it.ingredient_b}): ${it.level_vi}${ml}`
      );
    });
  }

  const warnings = [...a.herbal_warnings, ...a.unmapped_warnings];
  if (warnings.length > 0) {
    lines.push("", "## Lưu ý thiếu dữ liệu / Đông dược");
    warnings.forEach((w) => lines.push(`- ${w}`));
  }

  if (a.explanation) {
    lines.push("", "## Diễn giải tiếng Việt", a.explanation);
  }

  lines.push(
    "",
    "---",
    "Lưu ý: Thông tin chỉ mang tính tham khảo, không thay thế tư vấn của bác sĩ hoặc dược sĩ."
  );
  return lines.join("\n");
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
  const [settings, setSettings] = useState(() => loadSettings(getSettingsKey(user)));
  const [activeId, setActiveId] = useState(() => sessions[0]?.id || "");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Basic web features state
  const [health, setHealth] = useState({ state: "loading", data: null });
  const [searchQuery, setSearchQuery] = useState("");
  const [editingSessionId, setEditingSessionId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const [importStatus, setImportStatus] = useState(null);
  const [copiedMsgId, setCopiedMsgId] = useState("");
  const [extraDrugInputs, setExtraDrugInputs] = useState({});
  const [addingDrugMsgId, setAddingDrugMsgId] = useState(null);
  const [extraDrugError, setExtraDrugError] = useState({});

  const threadEndRef = useRef(null);
  const abortRef = useRef(null);
  const googleBtnRef = useRef(null);
  const importInputRef = useRef(null);

  const activeSession = sessions.find((s) => s.id === activeId) || sessions[0];

  const checkHealth = useCallback(async () => {
    setHealth({ state: "loading", data: null });
    try {
      const data = await getHealth();
      setHealth({ state: "ok", data });
    } catch {
      setHealth({ state: "error", data: null });
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  useEffect(() => {
    try {
      localStorage.setItem(
        getSessionKey(user),
        JSON.stringify(sessions.slice(0, MAX_SESSIONS))
      );
    } catch {
      // ignore quota errors
    }
  }, [sessions, user]);

  useEffect(() => {
    try {
      localStorage.setItem(getSettingsKey(user), JSON.stringify(settings));
    } catch {
      // ignore quota errors
    }
  }, [settings, user]);

  useEffect(() => {
    if (!settingsOpen) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setSettingsOpen(false);
        setConfirmClearAll(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [settingsOpen]);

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
            const nextSessions = loadSessions(getSessionKey(verified));
            const nextSettings = loadSettings(getSettingsKey(verified));
            setUser(verified);
            setSessions(nextSessions);
            setSettings(nextSettings);
            setActiveId(nextSessions[0]?.id || "");
            setSearchQuery("");
            setEditingSessionId(null);
          } catch (err) {
            setAuthError(err.message || "Đăng nhập Google thất bại.");
          }
        },
      });
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "medium",
        width: 196,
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
    const guestSessions = loadSessions(getSessionKey(null));
    const guestSettings = loadSettings(getSettingsKey(null));
    setUser(null);
    setAuthError("");
    setSessions(guestSessions);
    setSettings(guestSettings);
    setActiveId(guestSessions[0]?.id || "");
    setSearchQuery("");
    setEditingSessionId(null);
    setConfirmClearAll(false);
    setImportStatus(null);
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
    if (editingSessionId === id) {
      setEditingSessionId(null);
    }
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

  function handleStartRename(e, session) {
    e.stopPropagation();
    setEditingSessionId(session.id);
    setEditingTitle(session.title);
  }

  function handleCommitRename(sessionId) {
    const trimmed = editingTitle.trim();
    if (trimmed) {
      updateSession(sessionId, (s) => ({ ...s, title: trimmed }));
    }
    setEditingSessionId(null);
    setEditingTitle("");
  }

  function handleCancelRename() {
    setEditingSessionId(null);
    setEditingTitle("");
  }

  function handleClearAllSessions() {
    const fresh = makeSession();
    setSessions([fresh]);
    setActiveId(fresh.id);
    setSearchQuery("");
    setEditingSessionId(null);
    setConfirmClearAll(false);
    setImportStatus({ type: "ok", text: "Đã xóa toàn bộ lịch sử phiên của tài khoản này." });
  }

  function handleExportSessions() {
    try {
      const payload = {
        app: "MedSafe AI",
        exportedAt: new Date().toISOString(),
        account: user?.email || "guest",
        sessions,
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const dateStr = new Date().toISOString().slice(0, 10);
      a.download = `medsafe-history-${dateStr}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setImportStatus({ type: "ok", text: `Đã xuất ${sessions.length} phiên ra tệp JSON.` });
    } catch {
      setImportStatus({ type: "error", text: "Không thể xuất tệp lịch sử." });
    }
  }

  function handleImportSessions(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result || ""));
        const list = Array.isArray(parsed)
          ? parsed
          : Array.isArray(parsed?.sessions)
          ? parsed.sessions
          : null;
        if (!list) {
          setImportStatus({
            type: "error",
            text: "Tệp JSON không đúng định dạng lịch sử MedSafe AI.",
          });
          return;
        }
        const valid = list.filter(isValidSession);
        if (valid.length === 0) {
          setImportStatus({
            type: "error",
            text: "Không tìm thấy phiên kiểm tra hợp lệ nào trong tệp.",
          });
          return;
        }

        setSessions((prev) => {
          const existingIds = new Set(prev.map((s) => s.id));
          const toAdd = valid.filter((s) => !existingIds.has(s.id));
          // Drop untouched default empty session when importing real data
          const base =
            prev.length === 1 && prev[0].messages.length === 0 && toAdd.length > 0
              ? []
              : prev;
          const merged = [...toAdd, ...base].slice(0, MAX_SESSIONS);
          if (merged.length > 0) {
            setActiveId(merged[0].id);
          }
          setImportStatus({
            type: "ok",
            text:
              toAdd.length > 0
                ? `Đã nhập thêm ${toAdd.length} phiên mới.`
                : "Các phiên trong tệp đã có sẵn trong lịch sử.",
          });
          return merged.length > 0 ? merged : [makeSession()];
        });
      } catch {
        setImportStatus({
          type: "error",
          text: "Không đọc được tệp JSON. Vui lòng kiểm tra lại tệp.",
        });
      }
    };
    reader.readAsText(file);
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
        skippedIndices: {},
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

  function handleToggleSkipDrug(msgId, queryIdx) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) => {
        if (m.id !== msgId) return m;
        const skipped = { ...(m.skippedIndices || {}) };
        if (skipped[queryIdx]) {
          delete skipped[queryIdx];
        } else {
          skipped[queryIdx] = true;
        }
        return { ...m, skippedIndices: skipped };
      }),
    }));
  }

  async function handleAddExtraDrug(msgId) {
    const query = (extraDrugInputs[msgId] || "").trim();
    if (!query || addingDrugMsgId || busy) return;

    const targetId = activeSession.id;
    setAddingDrugMsgId(msgId);
    setExtraDrugError((prev) => ({ ...prev, [msgId]: "" }));

    try {
      const data = await resolveDrugs([query]);
      const added = data?.results || [];
      if (added.length === 0) {
        setExtraDrugError((prev) => ({
          ...prev,
          [msgId]: "Không tìm thấy kết quả cho tên thuốc này.",
        }));
        return;
      }

      updateSession(targetId, (s) => ({
        ...s,
        messages: s.messages.map((m) => {
          if (m.id !== msgId) return m;
          const baseIdx = (m.results || []).length;
          const nextSelected = { ...(m.selectedIds || {}) };
          added.forEach((item, offset) => {
            if (item.candidates && item.candidates.length > 0) {
              nextSelected[baseIdx + offset] = item.candidates[0].id;
            }
          });
          return {
            ...m,
            results: [...(m.results || []), ...added],
            selectedIds: nextSelected,
          };
        }),
      }));
      setExtraDrugInputs((prev) => ({ ...prev, [msgId]: "" }));
    } catch (err) {
      setExtraDrugError((prev) => ({
        ...prev,
        [msgId]: err.message || "Không thể tìm thêm thuốc lúc này.",
      }));
    } finally {
      setAddingDrugMsgId(null);
    }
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
    const ids = getActiveSelectedIds(msg);
    if (ids.length === 0 || ids.length > MAX_DRUGS) return;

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
      const data = await analyzeDrugs(ids, settings.includeAi, controller.signal);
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

  async function handleCopyAnalysis(msgId, analysisData) {
    try {
      await navigator.clipboard.writeText(formatAnalysisForCopy(analysisData));
      setCopiedMsgId(msgId);
      setTimeout(() => {
        setCopiedMsgId((curr) => (curr === msgId ? "" : curr));
      }, 2000);
    } catch {
      // ignore clipboard errors
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmitText();
    }
  }

  const normalizedSearch = searchQuery.trim().toLowerCase();
  const filteredSessions = normalizedSearch
    ? sessions.filter((s) => s.title.toLowerCase().includes(normalizedSearch))
    : sessions;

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

        <div className="sidebar-search">
          <Search size={13} strokeWidth={1.5} className="sidebar-search-icon" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm phiên..."
            aria-label="Tìm kiếm phiên kiểm tra"
          />
          {searchQuery && (
            <button
              type="button"
              className="sidebar-search-clear"
              aria-label="Xóa từ khóa tìm kiếm"
              onClick={() => setSearchQuery("")}
            >
              <X size={12} strokeWidth={1.5} />
            </button>
          )}
        </div>

        <div className="sidebar-scroll">
          <div className="sidebar-label">
            Lịch sử ({filteredSessions.length})
          </div>
          <div className="sidebar-list">
            {filteredSessions.length === 0 ? (
              <div className="sidebar-empty">Không tìm thấy phiên phù hợp.</div>
            ) : (
              filteredSessions.map((s) => {
                const isEditing = editingSessionId === s.id;
                return (
                  <div
                    key={s.id}
                    role="button"
                    tabIndex={0}
                    className={`sidebar-item ${s.id === activeSession.id ? "active" : ""}`}
                    onClick={() => {
                      if (isEditing) return;
                      setActiveId(s.id);
                      setSidebarOpen(false);
                    }}
                    onKeyDown={(e) => {
                      if (!isEditing && e.key === "Enter") setActiveId(s.id);
                    }}
                  >
                    {isEditing ? (
                      <input
                        type="text"
                        className="sidebar-rename-input"
                        value={editingTitle}
                        autoFocus
                        onClick={(e) => e.stopPropagation()}
                        onChange={(e) => setEditingTitle(e.target.value)}
                        onBlur={() => handleCommitRename(s.id)}
                        onKeyDown={(e) => {
                          e.stopPropagation();
                          if (e.key === "Enter") handleCommitRename(s.id);
                          if (e.key === "Escape") handleCancelRename();
                        }}
                      />
                    ) : (
                      <>
                        <span className="sidebar-item-text">{s.title}</span>
                        <span className="sidebar-item-actions">
                          <span
                            className="sidebar-item-act"
                            title="Đổi tên phiên"
                            onClick={(e) => handleStartRename(e, s)}
                          >
                            <Pencil size={13} strokeWidth={1.5} />
                          </span>
                          <span
                            className="sidebar-item-act"
                            title="Xóa phiên"
                            onClick={(e) => handleDeleteSession(e, s.id)}
                          >
                            <Trash2 size={13} strokeWidth={1.5} />
                          </span>
                        </span>
                      </>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="sidebar-account">
          {user ? (
            <div className="account-row">
              <button
                type="button"
                className="account-trigger"
                onClick={() => {
                  setImportStatus(null);
                  setConfirmClearAll(false);
                  setSettingsOpen(true);
                }}
              >
                {user.picture ? (
                  <img src={user.picture} alt={user.name} className="account-avatar" />
                ) : (
                  <span className="account-avatar-fallback">
                    <User size={14} strokeWidth={1.5} />
                  </span>
                )}
                <div className="account-info">
                  <div className="account-name">{user.name}</div>
                  <div className="account-sub">{user.email}</div>
                </div>
              </button>
              <button
                type="button"
                className="icon-btn"
                title="Tài khoản & Cài đặt"
                aria-label="Mở Tài khoản và Cài đặt"
                onClick={() => {
                  setImportStatus(null);
                  setConfirmClearAll(false);
                  setSettingsOpen(true);
                }}
              >
                <Settings size={15} strokeWidth={1.5} />
              </button>
            </div>
          ) : (
            <div className="account-guest-block">
              {GOOGLE_CLIENT_ID && (
                <div>
                  <div ref={googleBtnRef} className="google-btn-slot" />
                  {authError && <div className="auth-error">{authError}</div>}
                </div>
              )}
              <div className="account-row">
                <button
                  type="button"
                  className="account-trigger"
                  onClick={() => {
                    setImportStatus(null);
                    setConfirmClearAll(false);
                    setSettingsOpen(true);
                  }}
                >
                  <span className="account-avatar-fallback">
                    <User size={14} strokeWidth={1.5} />
                  </span>
                  <div className="account-info">
                    <div className="account-name">Chế độ khách</div>
                    <div className="account-sub">Tài khoản & Cài đặt</div>
                  </div>
                </button>
                <button
                  type="button"
                  className="icon-btn"
                  title="Tài khoản & Cài đặt"
                  aria-label="Mở Tài khoản và Cài đặt"
                  onClick={() => {
                    setImportStatus(null);
                    setConfirmClearAll(false);
                    setSettingsOpen(true);
                  }}
                >
                  <Settings size={15} strokeWidth={1.5} />
                </button>
              </div>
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

          <div className="topbar-right">
            {health.state === "loading" && (
              <span className="health-pill" title="Máy chủ miễn phí có thể mất ~30 giây để khởi động lại">
                <span className="status-sq muted" />
                Đang kết nối...
              </span>
            )}
            {health.state === "ok" && (
              <span
                className="health-pill ok"
                title={`VN Drugs: ${health.data?.vn_drugs?.toLocaleString() || 0} · DDInter pairs: ${health.data?.ddinter_pairs?.toLocaleString() || 0}`}
              >
                <span className="status-sq ok" />
                Sẵn sàng
              </span>
            )}
            {health.state === "error" && (
              <button
                type="button"
                className="health-pill error"
                onClick={checkHealth}
                title="Bấm để kết nối lại máy chủ"
              >
                <span className="status-sq error" />
                Mất kết nối
                <RefreshCw size={11} strokeWidth={1.5} />
              </button>
            )}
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

                <div className="starter-grid">
                  {STARTER_EXAMPLES.map((ex, idx) => (
                    <button
                      key={idx}
                      type="button"
                      className="starter-card"
                      disabled={busy}
                      onClick={() => handleSubmitText(ex.text)}
                    >
                      <span className="starter-title">{ex.title}</span>
                      <span className="starter-sub">{ex.sub}</span>
                    </button>
                  ))}
                </div>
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
                const activeIds = getActiveSelectedIds(msg);
                const selectedCount = activeIds.length;
                const overLimit = selectedCount > MAX_DRUGS;
                const isAddingThis = addingDrugMsgId === msg.id;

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
                            className="btn-link no-print"
                            onClick={() => handleReopenResolve(msg.id)}
                          >
                            Đổi lựa chọn
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="hairline-panel">
                        <div className="resolve-list">
                          {msg.results.map((item, qIdx) => {
                            const isSkipped = Boolean(msg.skippedIndices?.[qIdx]);
                            return (
                              <div
                                key={qIdx}
                                className={`resolve-block ${isSkipped ? "skipped" : ""}`}
                              >
                                <div className="resolve-block-head">
                                  <span className="resolve-query">"{item.query}"</span>
                                  <div className="resolve-head-right">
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
                                    <button
                                      type="button"
                                      className="btn-link"
                                      onClick={() => handleToggleSkipDrug(msg.id, qIdx)}
                                    >
                                      {isSkipped ? "Khôi phục" : "Bỏ qua"}
                                    </button>
                                  </div>
                                </div>

                                {!isSkipped && (
                                  <>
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
                                  </>
                                )}
                              </div>
                            );
                          })}
                        </div>

                        <div className="add-drug-bar no-print">
                          <input
                            type="text"
                            value={extraDrugInputs[msg.id] || ""}
                            disabled={busy || isAddingThis}
                            placeholder="Thiếu thuốc? Nhập thêm tên thuốc..."
                            onChange={(e) =>
                              setExtraDrugInputs((prev) => ({
                                ...prev,
                                [msg.id]: e.target.value,
                              }))
                            }
                            onKeyDown={(e) => {
                              if (e.key === "Enter") {
                                e.preventDefault();
                                handleAddExtraDrug(msg.id);
                              }
                            }}
                          />
                          <button
                            type="button"
                            className="btn-link"
                            disabled={
                              busy ||
                              isAddingThis ||
                              !(extraDrugInputs[msg.id] || "").trim()
                            }
                            onClick={() => handleAddExtraDrug(msg.id)}
                          >
                            {isAddingThis ? "Đang tìm..." : "+ Thêm thuốc"}
                          </button>
                        </div>
                        {extraDrugError[msg.id] && (
                          <div className="inline-error">{extraDrugError[msg.id]}</div>
                        )}

                        <div className="card-actions">
                          <span className="resolve-msg mono" style={{ marginBottom: 0 }}>
                            {overLimit
                              ? `VƯỢT GIỚI HẠN (${selectedCount}/${MAX_DRUGS} THUỐC)`
                              : `ĐÃ CHỌN ${selectedCount} THUỐC`}
                          </span>
                          <button
                            type="button"
                            className="btn-primary"
                            disabled={busy || selectedCount === 0 || overLimit}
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
                const isCopied = copiedMsgId === msg.id;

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

                    <div className="analysis-actions no-print">
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={() => handleCopyAnalysis(msg.id, a)}
                      >
                        {isCopied ? (
                          <>
                            <Check size={12} strokeWidth={1.5} />
                            Đã sao chép
                          </>
                        ) : (
                          <>
                            <Copy size={12} strokeWidth={1.5} />
                            Sao chép kết quả
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={() => window.print()}
                      >
                        <Printer size={12} strokeWidth={1.5} />
                        In / Lưu PDF
                      </button>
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
              <div className="busy-pill-card no-print">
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
              maxLength={MAX_TEXT_LENGTH}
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
                    {input.length > 1500 && (
                      <span className="mono">
                        {" "}· {input.length}/{MAX_TEXT_LENGTH}
                      </span>
                    )}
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

      {settingsOpen && (
        <div
          className="modal-backdrop"
          onClick={() => {
            setSettingsOpen(false);
            setConfirmClearAll(false);
          }}
        >
          <div
            className="modal-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby="settings-modal-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-head">
              <div id="settings-modal-title" className="modal-title">
                Tài khoản & Cài đặt
              </div>
              <button
                type="button"
                className="icon-btn"
                aria-label="Đóng"
                onClick={() => {
                  setSettingsOpen(false);
                  setConfirmClearAll(false);
                }}
              >
                <X size={16} strokeWidth={1.5} />
              </button>
            </div>

            <div className="modal-body">
              <section className="modal-section">
                <div className="section-kicker">01 // Tài khoản</div>
                {user ? (
                  <div className="modal-account-card">
                    <div className="modal-account-left">
                      {user.picture ? (
                        <img
                          src={user.picture}
                          alt={user.name}
                          className="account-avatar lg"
                        />
                      ) : (
                        <span className="account-avatar-fallback lg">
                          <User size={16} strokeWidth={1.5} />
                        </span>
                      )}
                      <div>
                        <div className="account-name">{user.name}</div>
                        <div className="account-sub">{user.email}</div>
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn-link btn-with-icon"
                      onClick={handleLogout}
                    >
                      <LogOut size={12} strokeWidth={1.5} />
                      Đăng xuất
                    </button>
                  </div>
                ) : (
                  <div className="modal-account-card">
                    <div className="modal-account-left">
                      <span className="account-avatar-fallback lg">
                        <User size={16} strokeWidth={1.5} />
                      </span>
                      <div>
                        <div className="account-name">Chế độ khách</div>
                        <div className="account-sub">
                          Chưa đăng nhập Google (có thể đăng nhập ở thanh bên)
                        </div>
                      </div>
                    </div>
                  </div>
                )}
                <p className="modal-note">
                  Đang lưu <span className="mono">{sessions.length}</span> phiên kiểm tra cục bộ trên trình duyệt này (tách riêng theo từng tài khoản Google/Khách).
                </p>
              </section>

              <section className="modal-section">
                <div className="section-kicker">02 // Phân tích</div>
                <label className="setting-toggle">
                  <div>
                    <div className="setting-label">Diễn giải tiếng Việt bằng AI</div>
                    <div className="setting-desc">
                      Tắt để trả kết quả tóm tắt trực tiếp từ dữ liệu nhanh hơn, không gọi Groq AI.
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={settings.includeAi}
                    onChange={(e) =>
                      setSettings((prev) => ({
                        ...prev,
                        includeAi: e.target.checked,
                      }))
                    }
                  />
                </label>
              </section>

              <section className="modal-section">
                <div className="section-kicker">03 // Dữ liệu phiên</div>
                <div className="modal-data-actions">
                  <button
                    type="button"
                    className="btn-link btn-with-icon"
                    onClick={handleExportSessions}
                  >
                    <Download size={12} strokeWidth={1.5} />
                    Xuất JSON
                  </button>
                  <button
                    type="button"
                    className="btn-link btn-with-icon"
                    onClick={() => importInputRef.current?.click()}
                  >
                    <Upload size={12} strokeWidth={1.5} />
                    Nhập JSON
                  </button>
                  <input
                    ref={importInputRef}
                    type="file"
                    accept="application/json,.json"
                    style={{ display: "none" }}
                    onChange={handleImportSessions}
                  />

                  {!confirmClearAll ? (
                    <button
                      type="button"
                      className="btn-link btn-danger btn-with-icon"
                      onClick={() => setConfirmClearAll(true)}
                    >
                      <Trash2 size={12} strokeWidth={1.5} />
                      Xóa toàn bộ lịch sử
                    </button>
                  ) : (
                    <div className="confirm-inline">
                      <button
                        type="button"
                        className="btn-link btn-danger-solid"
                        onClick={handleClearAllSessions}
                      >
                        Xác nhận xóa hết
                      </button>
                      <button
                        type="button"
                        className="btn-link"
                        onClick={() => setConfirmClearAll(false)}
                      >
                        Hủy
                      </button>
                    </div>
                  )}
                </div>

                {importStatus && (
                  <div className={`modal-status ${importStatus.type}`}>
                    {importStatus.text}
                  </div>
                )}
              </section>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
