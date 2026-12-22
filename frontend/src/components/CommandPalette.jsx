import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  MessageSquare,
  Moon,
  Pill,
  Plus,
  Search,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { autocompleteDrugs } from "../api.js";

export default function CommandPalette({
  open,
  onClose,
  sessions,
  onSelectSession,
  onNewSession,
  onChangeView,
  onOpenDrugDetail,
  onOpenSettings,
  theme,
  onToggleTheme,
}) {
  const [query, setQuery] = useState("");
  const [drugs, setDrugs] = useState([]);
  const [loading, setLoading] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setDrugs([]);
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    const q = query.trim();
    if (!open || q.length < 2) {
      setDrugs([]);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await autocompleteDrugs(q, 5, controller.signal);
        setDrugs(res?.items || []);
      } catch {
        setDrugs([]);
      } finally {
        setLoading(false);
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, open]);

  if (!open) return null;

  const qLower = query.trim().toLowerCase();
  const matchedSessions = qLower
    ? sessions.filter((s) => s.title.toLowerCase().includes(qLower)).slice(0, 5)
    : sessions.slice(0, 4);

  const actions = [
    {
      id: "new-session",
      label: "Tạo phiên kiểm tra mới",
      icon: Plus,
      run: () => {
        onNewSession();
        onClose();
      },
    },
    {
      id: "go-checker",
      label: "Chuyển tới Kiểm tra tương tác",
      icon: MessageSquare,
      run: () => {
        onChangeView("checker");
        onClose();
      },
    },
    {
      id: "go-directory",
      label: "Chuyển tới Tra cứu thuốc VN",
      icon: BookOpen,
      run: () => {
        onChangeView("directory");
        onClose();
      },
    },
    {
      id: "go-cabinet",
      label: "Chuyển tới Tủ thuốc cá nhân",
      icon: Pill,
      run: () => {
        onChangeView("cabinet");
        onClose();
      },
    },
    {
      id: "open-settings",
      label: "Mở Cài đặt hệ thống",
      icon: Settings,
      run: () => {
        onOpenSettings();
        onClose();
      },
    },
    {
      id: "toggle-theme",
      label: theme === "light" ? "Chuyển sang giao diện Tối" : "Chuyển sang giao diện Sáng",
      icon: theme === "light" ? Moon : Sun,
      run: () => {
        onToggleTheme();
        onClose();
      },
    },
  ].filter((a) => !qLower || a.label.toLowerCase().includes(qLower));

  return (
    <div className="modal-backdrop cmd-backdrop" onClick={onClose}>
      <div
        className="cmd-panel"
        role="dialog"
        aria-modal="true"
        aria-label="Tìm nhanh"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="cmd-input-row">
          <Search size={16} strokeWidth={1.5} className="cmd-search-icon" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tìm thuốc, phiên kiểm tra hoặc lệnh nhanh..."
          />
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <X size={16} strokeWidth={1.5} />
          </button>
        </div>

        <div className="cmd-body">
          {query.trim().length >= 2 && (
            <div className="cmd-section">
              <div className="cmd-section-title">
                Thuốc Việt Nam {loading ? "(đang tìm...)" : `(${drugs.length})`}
              </div>
              {drugs.length === 0 && !loading ? (
                <div className="cmd-empty">Không tìm thấy thuốc phù hợp.</div>
              ) : (
                drugs.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    className="cmd-item"
                    onClick={() => {
                      onOpenDrugDetail(d.id);
                      onClose();
                    }}
                  >
                    <Pill size={14} strokeWidth={1.5} />
                    <div className="cmd-item-info">
                      <div className="cmd-item-title">{d.ten_thuoc_short}</div>
                      <div className="cmd-item-sub">
                        {d.hoat_chat_raw || "Không rõ hoạt chất"}
                        {d.ham_luong ? ` · ${d.ham_luong}` : ""}
                      </div>
                    </div>
                    {d.is_herbal && <span className="tag tag-outline">Đông dược</span>}
                  </button>
                ))
              )}
            </div>
          )}

          {actions.length > 0 && (
            <div className="cmd-section">
              <div className="cmd-section-title">Thao tác nhanh</div>
              {actions.map((a) => {
                const Icon = a.icon;
                return (
                  <button key={a.id} type="button" className="cmd-item" onClick={a.run}>
                    <Icon size={14} strokeWidth={1.5} />
                    <span className="cmd-item-title">{a.label}</span>
                  </button>
                );
              })}
            </div>
          )}

          {matchedSessions.length > 0 && (
            <div className="cmd-section">
              <div className="cmd-section-title">Phiên gần đây</div>
              {matchedSessions.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className="cmd-item"
                  onClick={() => {
                    onSelectSession(s.id);
                    onClose();
                  }}
                >
                  <MessageSquare size={14} strokeWidth={1.5} />
                  <span className="cmd-item-title">{s.title}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
