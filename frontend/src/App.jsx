import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import {
  addCabinetItem,
  analyzeDrugs,
  deleteCabinetItem,
  deleteSessionCloud,
  fetchCabinet,
  fetchSessions,
  getAccessToken,
  getAuthMe,
  getHealth,
  logoutBackend,
  resolveDrugs,
  resolveFromText,
  setAccessToken,
  updateCabinetItem,
  upsertSession,
  verifyGoogleToken,
} from "./api.js";
import AboutModal from "./components/AboutModal.jsx";
import CommandPalette from "./components/CommandPalette.jsx";
import LoginModal from "./components/LoginModal.jsx";
import SettingsModal from "./components/SettingsModal.jsx";
import Sidebar from "./components/Sidebar.jsx";
import Topbar from "./components/Topbar.jsx";
import UpgradeModal from "./components/UpgradeModal.jsx";
import { getActiveSelectedIds } from "./utils/format.js";
import {
  USER_STORAGE_KEY,
  getCabinetKey,
  getSessionKey,
  getSettingsKey,
  isValidCabinetItem,
  isValidSession,
  loadCabinet,
  loadSessions,
  loadSettings,
  makeSession,
} from "./utils/storage.js";
import CabinetView from "./views/CabinetView.jsx";
import CheckerView from "./views/CheckerView.jsx";
import DirectoryView from "./views/DirectoryView.jsx";

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
const PENDING_DRAFT_KEY = "medsafe_pending_draft_v1";
const MAX_DRUGS = 20;

export default function App() {
  const [user, setUser] = useState(() => {
    try {
      const token = getAccessToken();
      if (!token) {
        localStorage.removeItem(USER_STORAGE_KEY);
        return null;
      }
      const raw = localStorage.getItem(USER_STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [entitlements, setEntitlements] = useState(null);
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(""); // "" | "Đang đăng nhập..." | "Đang đăng xuất..."

  const [sessions, setSessions] = useState(() => [makeSession()]);
  const [settings, setSettings] = useState(() => loadSettings(getSettingsKey(user)));
  const [cabinet, setCabinet] = useState(() => []);

  const [activeView, setActiveView] = useState("checker");
  const [selectedDrugId, setSelectedDrugId] = useState(null);
  const [activeId, setActiveId] = useState(() => sessions[0]?.id || "");
  const [input, setInput] = useState("");
  const [quickDrugs, setQuickDrugs] = useState([]);
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("");

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [loginReason, setLoginReason] = useState("");
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const [upgradeReason, setUpgradeReason] = useState("");
  const [pendingDraft, setPendingDraft] = useState(() => {
    try {
      const raw = sessionStorage.getItem(PENDING_DRAFT_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [importStatus, setImportStatus] = useState(null);
  const [health, setHealth] = useState({ state: "loading", data: null });

  const threadEndRef = useRef(null);
  const abortRef = useRef(null);
  const googleBtnRef = useRef(null);

  const activeSession = sessions.find((s) => s.id === activeId) || sessions[0];
  const cabinetActiveItems = useMemo(
    () => cabinet.filter((item) => item.active !== false),
    [cabinet]
  );
  const cabinetIds = useMemo(() => new Set(cabinet.map((c) => c.id)), [cabinet]);
  const isPlus = Boolean(entitlements?.is_plus);

  const savePendingDraft = (draft) => {
    setPendingDraft(draft);
    try {
      if (draft) sessionStorage.setItem(PENDING_DRAFT_KEY, JSON.stringify(draft));
      else sessionStorage.removeItem(PENDING_DRAFT_KEY);
    } catch {
      // ignore storage errors
    }
  };

  const openLoginGate = useCallback((reason = "", draft = null) => {
    if (draft) savePendingDraft(draft);
    setLoginReason(reason);
    setLoginOpen(true);
  }, []);

  const openUpgradeModal = useCallback((reason = "") => {
    setUpgradeReason(reason);
    setUpgradeOpen(true);
  }, []);

  const checkHealth = useCallback(async () => {
    setHealth({ state: "loading", data: null });
    try {
      const data = await getHealth();
      setHealth({ state: "ok", data });
    } catch {
      setHealth({ state: "error", data: null });
    }
  }, []);

  const refreshMe = useCallback(async () => {
    if (!getAccessToken() && !user) return null;
    try {
      const me = await getAuthMe();
      setEntitlements(me.entitlements || null);
      return me;
    } catch (err) {
      if (err.status === 401) {
        setAccessToken("");
        localStorage.removeItem(USER_STORAGE_KEY);
        setUser(null);
        setEntitlements(null);
      }
      return null;
    }
  }, [user]);

  const syncCloudData = useCallback(async () => {
    try {
      const [sessRes, cabRes] = await Promise.all([fetchSessions(), fetchCabinet()]);
      if (Array.isArray(sessRes?.items) && sessRes.items.length > 0) {
        setSessions(sessRes.items);
        setActiveId(sessRes.items[0].id);
      }
      if (Array.isArray(cabRes?.items)) {
        setCabinet(
          cabRes.items.map((item) => ({
            ...item,
            id: item.drug_id,
            cloudId: item.id,
          }))
        );
      }
    } catch {
      // silent fallback to local cache if backend unavailable
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  useEffect(() => {
    if (getAccessToken()) {
      refreshMe().then((me) => {
        if (me) syncCloudData();
      });
    }
  }, [refreshMe, syncCloudData]);

  // Global Ctrl+K / Cmd+K shortcut
  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Persist only settings locally; sessions & cabinet live in Neon Postgres for logged-in users
  useEffect(() => {
    try {
      localStorage.setItem(getSettingsKey(user), JSON.stringify(settings));
    } catch {
      // ignore quota errors
    }
  }, [settings, user]);

  // Theme application
  useEffect(() => {
    const applyTheme = () => {
      const resolved =
        settings.theme === "system"
          ? window.matchMedia("(prefers-color-scheme: light)").matches
            ? "light"
            : "dark"
          : settings.theme;
      document.documentElement.dataset.theme = resolved;
    };
    applyTheme();
    if (settings.theme !== "system") return undefined;
    const mq = window.matchMedia("(prefers-color-scheme: light)");
    mq.addEventListener?.("change", applyTheme);
    return () => mq.removeEventListener?.("change", applyTheme);
  }, [settings.theme]);

  useEffect(() => {
    document.documentElement.dataset.fontSize = settings.fontSize || "md";
  }, [settings.fontSize]);

  const handleGoogleCredential = useCallback(
    async (credential) => {
      setAuthError("");
      setAuthBusy("Đang đăng nhập...");
      try {
        const verified = await verifyGoogleToken(credential);
        if (verified.access_token) setAccessToken(verified.access_token);
        const userObj = {
          sub: verified.sub,
          email: verified.email,
          name: verified.name,
          picture: verified.picture || "",
          role: verified.role || "user",
        };
        localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(userObj));
        setUser(userObj);
        setEntitlements(verified.entitlements || null);
        setSettings(loadSettings(getSettingsKey(userObj)));
        setLoginOpen(false);
        setLoginReason("");
        setAuthBusy("Đang đồng bộ dữ liệu...");
        await syncCloudData();
      } catch (err) {
        setAuthError(err.message || "Đăng nhập Google thất bại.");
      } finally {
        setAuthBusy("");
      }
    },
    [syncCloudData]
  );

  // Google Sign-In button inside sidebar for guests
  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || user || !googleBtnRef.current) return;
    let cancelled = false;
    const initBtn = () => {
      if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return;
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: (resp) => {
          if (resp?.credential) handleGoogleCredential(resp.credential);
        },
      });
      googleBtnRef.current.innerHTML = "";
      const isDark = document.documentElement.dataset.theme !== "light";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: isDark ? "filled_black" : "outline",
        size: "medium",
        width: 224,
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
  }, [user, settings.theme, handleGoogleCredential]);

  useEffect(() => {
    if (activeView === "checker") {
      threadEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [activeSession?.messages.length, busy, activeView]);

  async function handleLogout() {
    setAuthBusy("Đang đăng xuất...");
    try {
      await logoutBackend();
      localStorage.removeItem(USER_STORAGE_KEY);
      setAccessToken("");
      if (window.google?.accounts?.id) {
        window.google.accounts.id.disableAutoSelect();
      }
      const fresh = makeSession();
      setUser(null);
      setEntitlements(null);
      setAuthError("");
      setSessions([fresh]);
      setSettings(loadSettings(getSettingsKey(null)));
      setCabinet([]);
      setQuickDrugs([]);
      setActiveId(fresh.id);
      setImportStatus(null);
      setSettingsOpen(false);
      await new Promise((r) => setTimeout(r, 260));
    } finally {
      setAuthBusy("");
    }
  }

  function updateSession(sessionId, updater, syncToCloud = false) {
    setSessions((prev) =>
      prev.map((s) => {
        if (s.id !== sessionId) return s;
        const next = updater(s);
        if (syncToCloud && user && getAccessToken()) {
          upsertSession(next).catch(() => {});
        }
        return next;
      })
    );
  }

  function handleApiError(err, fallbackText, targetId) {
    if (err?.status === 401) {
      openLoginGate(err.message);
      return;
    }
    if (err?.status === 429) {
      openUpgradeModal(err.message);
      return;
    }
    if (err?.status === 403) {
      openUpgradeModal(err.message);
      return;
    }
    if (targetId) {
      updateSession(targetId, (s) => ({
        ...s,
        messages: [
          ...s.messages,
          { id: `e-${Date.now()}`, role: "error", text: err?.message || fallbackText },
        ],
      }));
    }
  }

  function handleNewSession() {
    const fresh = makeSession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setActiveView("checker");
    setInput("");
    setQuickDrugs([]);
    setSidebarOpen(false);
  }

  function handleSelectSession(sessionId) {
    setActiveId(sessionId);
    setActiveView("checker");
  }

  function handleDeleteSession(e, id) {
    e.stopPropagation();
    if (user && getAccessToken()) {
      deleteSessionCloud(id).catch(() => {});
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

  function handleRenameSession(sessionId, title) {
    updateSession(sessionId, (s) => ({ ...s, title }), true);
  }

  function handleTogglePinSession(sessionId) {
    updateSession(sessionId, (s) => ({ ...s, pinned: !s.pinned }), true);
  }

  function handleClearAllSessions() {
    const fresh = makeSession();
    setSessions([fresh]);
    setActiveId(fresh.id);
    setImportStatus({ type: "ok", text: "Đã xóa toàn bộ lịch sử phiên cục bộ." });
  }

  function handleExportAll() {
    try {
      const payload = {
        app: "MedSafe AI",
        version: 2,
        exportedAt: new Date().toISOString(),
        account: user?.email || "guest",
        sessions,
        cabinet,
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `medsafe-backup-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setImportStatus({
        type: "ok",
        text: `Đã xuất ${sessions.length} phiên và ${cabinet.length} thuốc trong tủ ra tệp JSON.`,
      });
    } catch {
      setImportStatus({ type: "error", text: "Không thể xuất tệp sao lưu." });
    }
  }

  function handleImportAll(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(String(reader.result || ""));
        const sessionList = Array.isArray(parsed)
          ? parsed
          : Array.isArray(parsed?.sessions)
          ? parsed.sessions
          : [];
        const cabinetList = Array.isArray(parsed?.cabinet) ? parsed.cabinet : [];
        const validSessions = sessionList.filter(isValidSession);
        const validCabinet = cabinetList.filter(isValidCabinetItem);

        if (validSessions.length === 0 && validCabinet.length === 0) {
          setImportStatus({
            type: "error",
            text: "Tệp JSON không chứa phiên hoặc tủ thuốc MedSafe AI hợp lệ.",
          });
          return;
        }

        if (validSessions.length > 0) {
          setSessions((prev) => {
            const existingIds = new Set(prev.map((s) => s.id));
            const toAdd = validSessions.filter((s) => !existingIds.has(s.id));
            const base =
              prev.length === 1 && prev[0].messages.length === 0 && toAdd.length > 0
                ? []
                : prev;
            const merged = [...toAdd, ...base].slice(0, settings.maxSessions || 50);
            if (merged.length > 0) setActiveId(merged[0].id);
            return merged.length > 0 ? merged : [makeSession()];
          });
        }

        if (validCabinet.length > 0) {
          setCabinet((prev) => {
            const existingIds = new Set(prev.map((c) => c.id));
            const toAdd = validCabinet.filter((c) => !existingIds.has(c.id));
            return [...toAdd, ...prev];
          });
        }

        setImportStatus({
          type: "ok",
          text: `Đã khôi phục dữ liệu (${validSessions.length} phiên, ${validCabinet.length} thuốc trong tủ).`,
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

  const runDirectAnalyze = useCallback(
    async (drugs, sessionTitle) => {
      if (!drugs || drugs.length === 0 || busy) return;
      if (!user || !getAccessToken()) {
        openLoginGate("Đăng nhập Google để chạy phân tích tương tác thuốc.", {
          type: "quick",
          drugs,
          title: sessionTitle || "",
        });
        return;
      }

      const limited = drugs.slice(0, MAX_DRUGS);
      const fresh = makeSession(
        sessionTitle ||
          `Kiểm tra ${limited.length} thuốc (${limited
            .slice(0, 2)
            .map((d) => d.ten_thuoc_short)
            .join(", ")}${limited.length > 2 ? "..." : ""})`
      );
      fresh.messages = [
        {
          id: `u-${Date.now()}`,
          role: "user",
          queries: limited.map((d) => d.ten_thuoc_short),
        },
      ];
      setSessions((prev) => [fresh, ...prev]);
      setActiveId(fresh.id);
      setActiveView("checker");
      setSidebarOpen(false);
      setBusy(true);
      setBusyLabel("Đang phân tích tương tác...");

      const controller = new AbortController();
      abortRef.current = controller;
      try {
        const data = await analyzeDrugs(
          limited.map((d) => d.id),
          settings.includeAi,
          controller.signal
        );
        updateSession(
          fresh.id,
          (s) => ({
            ...s,
            messages: [
              ...s.messages,
              { id: `a-${Date.now()}`, role: "analysis", data, createdAt: Date.now() },
            ],
          }),
          true
        );
        refreshMe();
      } catch (err) {
        if (err.name !== "AbortError") {
          handleApiError(err, "Lỗi khi phân tích tương tác thuốc.", fresh.id);
        }
      } finally {
        abortRef.current = null;
        setBusy(false);
        setBusyLabel("");
      }
    },
    [busy, user, settings.includeAi, openLoginGate, refreshMe]
  );

  const handleSubmitText = useCallback(
    async (rawText) => {
      const text = (rawText ?? input).trim();
      if (!text || busy) return;

      // Soft-gate: guest can type freely, login prompt appears on Submit (preserving draft!)
      if (!user || !getAccessToken()) {
        openLoginGate(
          "Đăng nhập Google để gửi câu hỏi và nhận kết quả kiểm tra tương tác thuốc.",
          { type: "text", text }
        );
        return;
      }

      const targetId = activeSession.id;
      const isFirst = activeSession.messages.length === 0;
      const nextTitle = isFirst
        ? text.length > 42
          ? `${text.slice(0, 42)}...`
          : text
        : activeSession.title;

      updateSession(
        targetId,
        (s) => ({
          ...s,
          title: nextTitle,
          messages: [...s.messages, { id: `u-${Date.now()}`, role: "user", rawText: text }],
        }),
        true
      );
      setInput("");
      setActiveView("checker");
      setBusy(true);
      setBusyLabel("Đang trích xuất & tìm thuốc...");
      setSidebarOpen(false);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const data = await resolveFromText(text, controller.signal);
        if (!data.results || data.results.length === 0) {
          updateSession(
            targetId,
            (s) => ({
              ...s,
              messages: [
                ...s.messages,
                {
                  id: `e-${Date.now()}`,
                  role: "error",
                  text: 'Chưa nhận diện được tên thuốc nào trong câu vừa nhập. Hãy thử ghi rõ tên thuốc (ví dụ: "Sáng uống Panadol Extra với Warfarin").',
                },
              ],
            }),
            true
          );
          return;
        }

        const defaults = {};
        data.results.forEach((item, idx) => {
          if (item.candidates && item.candidates.length > 0) defaults[idx] = item.candidates[0].id;
        });

        updateSession(
          targetId,
          (s) => ({
            ...s,
            messages: [
              ...s.messages,
              {
                id: `r-${Date.now()}`,
                role: "resolve",
                results: data.results,
                extractMode: data.extract_mode,
                extractedQueries: data.extracted_queries || [],
                selectedIds: defaults,
                skippedIndices: {},
                confirmed: false,
              },
            ],
          }),
          true
        );
      } catch (err) {
        if (err.name !== "AbortError") {
          handleApiError(err, "Không thể kết nối máy chủ kiểm tra thuốc.", targetId);
        }
      } finally {
        abortRef.current = null;
        setBusy(false);
        setBusyLabel("");
      }
    },
    [input, busy, user, activeSession, openLoginGate]
  );

  // Auto-run preserved draft right after successful Google sign-in
  useEffect(() => {
    if (!user || !getAccessToken() || !pendingDraft || busy) return;
    const draft = pendingDraft;
    savePendingDraft(null);
    if (draft.type === "text" && draft.text) {
      handleSubmitText(draft.text);
    } else if (draft.type === "quick" && Array.isArray(draft.drugs)) {
      runDirectAnalyze(draft.drugs, draft.title);
    }
  }, [user, pendingDraft, busy, handleSubmitText, runDirectAnalyze]);

  function handleSelectCandidate(msgId, queryIdx, candId) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) =>
        m.id === msgId ? { ...m, selectedIds: { ...m.selectedIds, [queryIdx]: candId } } : m
      ),
    }));
  }

  function handleToggleSkipDrug(msgId, queryIdx) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) => {
        if (m.id !== msgId) return m;
        const skipped = { ...(m.skippedIndices || {}) };
        if (skipped[queryIdx]) delete skipped[queryIdx];
        else skipped[queryIdx] = true;
        return { ...m, skippedIndices: skipped };
      }),
    }));
  }

  async function handleAddExtraDrug(msgId, query) {
    try {
      const data = await resolveDrugs([query]);
      const added = data?.results || [];
      if (added.length === 0) return "Không tìm thấy kết quả cho tên thuốc này.";
      updateSession(activeSession.id, (s) => ({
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
      return "";
    } catch (err) {
      if (err?.status === 401) openLoginGate(err.message);
      return err.message || "Không thể tìm thêm thuốc lúc này.";
    }
  }

  function handleReopenResolve(msgId) {
    updateSession(activeSession.id, (s) => ({
      ...s,
      messages: s.messages.map((m) => (m.id === msgId ? { ...m, confirmed: false } : m)),
    }));
  }

  async function handleConfirmAnalyze(msg) {
    if (busy) return;
    if (!user || !getAccessToken()) {
      openLoginGate("Đăng nhập Google để xác nhận phân tích tương tác thuốc.");
      return;
    }
    const ids = getActiveSelectedIds(msg);
    if (ids.length === 0 || ids.length > MAX_DRUGS) return;
    const targetId = activeSession.id;
    updateSession(targetId, (s) => ({
      ...s,
      messages: s.messages.map((m) => (m.id === msg.id ? { ...m, confirmed: true } : m)),
    }));
    setBusy(true);
    setBusyLabel("Đang phân tích tương tác...");
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const data = await analyzeDrugs(ids, settings.includeAi, controller.signal);
      updateSession(
        targetId,
        (s) => ({
          ...s,
          messages: [
            ...s.messages,
            { id: `a-${Date.now()}`, role: "analysis", data, createdAt: Date.now() },
          ],
        }),
        true
      );
      refreshMe();
    } catch (err) {
      if (err.name === "AbortError") {
        updateSession(targetId, (s) => ({
          ...s,
          messages: s.messages.map((m) => (m.id === msg.id ? { ...m, confirmed: false } : m)),
        }));
      } else {
        updateSession(targetId, (s) => ({
          ...s,
          messages: s.messages.map((m) => (m.id === msg.id ? { ...m, confirmed: false } : m)),
        }));
        handleApiError(err, "Lỗi khi phân tích tương tác thuốc.", targetId);
      }
    } finally {
      abortRef.current = null;
      setBusy(false);
      setBusyLabel("");
    }
  }

  // Cabinet actions (server-synced when logged in)
  async function handleAddToCabinet(drug) {
    if (!user || !getAccessToken()) {
      openLoginGate("Đăng nhập Google để lưu thuốc vào tủ thuốc cá nhân đồng bộ.");
      return;
    }
    try {
      const saved = await addCabinetItem({
        drug_id: drug.id,
        ten_thuoc_short: drug.ten_thuoc_short,
        hoat_chat_raw: drug.hoat_chat_raw || "",
        ham_luong: drug.ham_luong || "",
        is_herbal: Boolean(drug.is_herbal),
        is_het_han: Boolean(drug.is_het_han),
        active: true,
        note: "",
      });
      setCabinet((prev) => {
        if (prev.some((c) => c.id === drug.id)) return prev;
        return [{ ...saved, id: saved.drug_id, cloudId: saved.id }, ...prev];
      });
      refreshMe();
    } catch (err) {
      handleApiError(err, "Không thêm được thuốc vào tủ.");
    }
  }

  async function handleToggleCabinetActive(drugId) {
    const target = cabinet.find((c) => c.id === drugId);
    if (!target) return;
    const nextActive = target.active === false;
    setCabinet((prev) =>
      prev.map((c) => (c.id === drugId ? { ...c, active: nextActive } : c))
    );
    if (user && getAccessToken() && target.cloudId) {
      try {
        await updateCabinetItem(target.cloudId, { active: nextActive });
      } catch {
        // revert silently on failure
      }
    }
  }

  function handleUpdateCabinetNote(drugId, note) {
    const target = cabinet.find((c) => c.id === drugId);
    setCabinet((prev) => prev.map((c) => (c.id === drugId ? { ...c, note } : c)));
    if (user && getAccessToken() && target?.cloudId) {
      updateCabinetItem(target.cloudId, { note }).catch(() => {});
    }
  }

  async function handleRemoveFromCabinet(drugId) {
    const target = cabinet.find((c) => c.id === drugId);
    setCabinet((prev) => prev.filter((c) => c.id !== drugId));
    if (user && getAccessToken() && target?.cloudId) {
      try {
        await deleteCabinetItem(target.cloudId);
        refreshMe();
      } catch {
        // ignore delete errors
      }
    }
  }

  function handleAddCabinetToQuick() {
    setQuickDrugs((prev) => {
      const existing = new Set(prev.map((d) => d.id));
      const merged = [...prev];
      cabinetActiveItems.forEach((c) => {
        if (!existing.has(c.id) && merged.length < MAX_DRUGS) {
          existing.add(c.id);
          merged.push(c);
        }
      });
      return merged;
    });
  }

  function handleOpenDrugDetail(drugId) {
    setSelectedDrugId(drugId);
    setActiveView("directory");
  }

  const topbarTitle =
    activeView === "directory"
      ? "Tra cứu thuốc VN"
      : activeView === "cabinet"
      ? "Tủ thuốc cá nhân"
      : activeSession.title;

  return (
    <div className="app-shell">
      <Sidebar
        activeView={activeView}
        onChangeView={setActiveView}
        sidebarOpen={sidebarOpen}
        setSidebarOpen={setSidebarOpen}
        sidebarCollapsed={sidebarCollapsed}
        setSidebarCollapsed={setSidebarCollapsed}
        sessions={sessions}
        activeSessionId={activeSession.id}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
        onDeleteSession={handleDeleteSession}
        onRenameSession={handleRenameSession}
        onTogglePinSession={handleTogglePinSession}
        cabinetActiveCount={cabinetActiveItems.length}
        user={user}
        entitlements={entitlements}
        onOpenUpgrade={() => openUpgradeModal("")}
        onOpenLogin={() => openLoginGate("")}
        onOpenSettings={() => {
          setImportStatus(null);
          setSettingsOpen(true);
        }}
        onOpenAbout={() => setAboutOpen(true)}
      />

      <main className="workspace">
        <Topbar
          title={topbarTitle}
          sidebarCollapsed={sidebarCollapsed}
          onExpandSidebar={() => setSidebarCollapsed(false)}
          onOpenMobileSidebar={() => setSidebarOpen(true)}
          onOpenCommandPalette={() => setCmdOpen(true)}
          healthState={health.state}
          onRetryHealth={checkHealth}
        />

        {activeView === "checker" && (
          <CheckerView
            activeSession={activeSession}
            input={input}
            setInput={setInput}
            quickDrugs={quickDrugs}
            setQuickDrugs={setQuickDrugs}
            busy={busy}
            busyLabel={busyLabel}
            settings={settings}
            isPlus={isPlus}
            onOpenUpgrade={openUpgradeModal}
            cabinetActiveItems={cabinetActiveItems}
            onSubmitText={handleSubmitText}
            onAnalyzeQuickDrugs={() => {
              const drugs = [...quickDrugs];
              setQuickDrugs([]);
              runDirectAnalyze(drugs);
            }}
            onStop={handleStop}
            onSelectCandidate={handleSelectCandidate}
            onToggleSkipDrug={handleToggleSkipDrug}
            onAddExtraDrug={handleAddExtraDrug}
            onReopenResolve={handleReopenResolve}
            onConfirmAnalyze={handleConfirmAnalyze}
            onAddCabinetToQuick={handleAddCabinetToQuick}
            onOpenDrugDetail={handleOpenDrugDetail}
            threadEndRef={threadEndRef}
          />
        )}

        {activeView === "directory" && (
          <DirectoryView
            selectedDrugId={selectedDrugId}
            setSelectedDrugId={setSelectedDrugId}
            settings={settings}
            cabinetIds={cabinetIds}
            onAddToCabinet={handleAddToCabinet}
            onCheckDrug={(drug) => {
              setSelectedDrugId(null);
              const drugs = [drug, ...cabinetActiveItems.filter((c) => c.id !== drug.id)];
              if (drugs.length > 1) {
                runDirectAnalyze(drugs, `Uống thêm ${drug.ten_thuoc_short} với tủ thuốc`);
              } else {
                setQuickDrugs([drug]);
                setActiveView("checker");
              }
            }}
          />
        )}

        {activeView === "cabinet" && (
          <CabinetView
            cabinet={cabinet}
            settings={settings}
            onAddDrug={handleAddToCabinet}
            onToggleActive={handleToggleCabinetActive}
            onUpdateNote={handleUpdateCabinetNote}
            onRemoveDrug={handleRemoveFromCabinet}
            onAnalyzeCabinet={() =>
              runDirectAnalyze(cabinetActiveItems, "Kiểm tra an toàn tủ thuốc cá nhân")
            }
            onCheckNewWithCabinet={(newDrug) => {
              const merged = [
                newDrug,
                ...cabinetActiveItems.filter((c) => c.id !== newDrug.id),
              ];
              runDirectAnalyze(merged, `Thử thêm ${newDrug.ten_thuoc_short} vào tủ thuốc`);
            }}
            onOpenDrugDetail={handleOpenDrugDetail}
          />
        )}
      </main>

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        setSettings={setSettings}
        sidebarCollapsed={sidebarCollapsed}
        setSidebarCollapsed={setSidebarCollapsed}
        user={user}
        entitlements={entitlements}
        onOpenUpgrade={() => {
          setSettingsOpen(false);
          openUpgradeModal("");
        }}
        onLogout={handleLogout}
        sessionsCount={sessions.length}
        cabinetCount={cabinet.length}
        health={health}
        onCheckHealth={checkHealth}
        onExportAll={handleExportAll}
        onImportAll={handleImportAll}
        onClearAllSessions={handleClearAllSessions}
        importStatus={importStatus}
        setImportStatus={setImportStatus}
      />

      <AboutModal open={aboutOpen} onClose={() => setAboutOpen(false)} health={health} />

      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        reason={loginReason}
        hasPendingDraft={Boolean(pendingDraft)}
        googleClientId={GOOGLE_CLIENT_ID}
        authError={authError}
        onCredential={handleGoogleCredential}
      />

      <UpgradeModal
        open={upgradeOpen}
        onClose={() => setUpgradeOpen(false)}
        reason={upgradeReason}
        user={user}
        onRequireLogin={(msg) => openLoginGate(msg)}
        onPaidSuccess={() => {
          refreshMe();
        }}
      />

      <CommandPalette
        open={cmdOpen}
        onClose={() => setCmdOpen(false)}
        sessions={sessions}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
        onChangeView={setActiveView}
        onOpenDrugDetail={handleOpenDrugDetail}
        onOpenSettings={() => {
          setImportStatus(null);
          setSettingsOpen(true);
        }}
        theme={settings.theme}
        onToggleTheme={() =>
          setSettings((prev) => ({
            ...prev,
            theme: prev.theme === "light" ? "dark" : "light",
          }))
        }
      />

      {authBusy && (
        <div className="auth-overlay" role="status" aria-live="polite">
          <div className="auth-overlay-card">
            <Loader2 size={22} strokeWidth={1.6} className="spin" />
            <span>{authBusy}</span>
          </div>
        </div>
      )}
    </div>
  );
}
