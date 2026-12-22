import React, { useState } from "react";
import {
  BookOpen,
  Info,
  MessageSquare,
  PanelLeftClose,
  Pencil,
  Pill,
  Pin,
  Plus,
  Search,
  Settings,
  Sparkles,
  Trash2,
  User,
  X,
} from "lucide-react";
import { sessionHasHighRisk } from "../utils/format.js";

export default function Sidebar({
  activeView,
  onChangeView,
  sidebarOpen,
  setSidebarOpen,
  sidebarCollapsed,
  setSidebarCollapsed,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewSession,
  onDeleteSession,
  onRenameSession,
  onTogglePinSession,
  cabinetActiveCount,
  user,
  entitlements,
  onOpenUpgrade,
  onOpenLogin,
  onOpenSettings,
  onOpenAbout,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [historyFilter, setHistoryFilter] = useState("all"); // all | risk | pinned
  const [editingSessionId, setEditingSessionId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");

  const normalizedSearch = searchQuery.trim().toLowerCase();
  const filteredSessions = sessions
    .filter((s) => {
      if (normalizedSearch && !s.title.toLowerCase().includes(normalizedSearch)) {
        return false;
      }
      if (historyFilter === "risk" && !sessionHasHighRisk(s)) return false;
      if (historyFilter === "pinned" && !s.pinned) return false;
      return true;
    })
    .sort((a, b) => {
      if (Boolean(a.pinned) !== Boolean(b.pinned)) return a.pinned ? -1 : 1;
      return (b.createdAt || 0) - (a.createdAt || 0);
    });

  function startRename(e, session) {
    e.stopPropagation();
    setEditingSessionId(session.id);
    setEditingTitle(session.title);
  }

  function commitRename(sessionId) {
    const trimmed = editingTitle.trim();
    if (trimmed) onRenameSession(sessionId, trimmed);
    setEditingSessionId(null);
    setEditingTitle("");
  }

  return (
    <>
      {sidebarOpen && (
        <div className="sidebar-backdrop" onClick={() => setSidebarOpen(false)} />
      )}

      <aside
        className={`sidebar ${sidebarOpen ? "open" : ""} ${
          sidebarCollapsed ? "collapsed" : ""
        }`}
      >
        <div className="sidebar-top">
          <div className="brand">
            <div className="brand-mark">
              <Pill size={12} strokeWidth={1.5} />
            </div>
            <span className="brand-name">MedSafe</span>
          </div>
          <button
            className="icon-btn desktop-only"
            type="button"
            aria-label="Thu gọn thanh bên"
            title="Thu gọn thanh bên"
            onClick={() => setSidebarCollapsed(true)}
          >
            <PanelLeftClose size={16} strokeWidth={1.5} />
          </button>
          <button
            className="icon-btn mobile-only"
            type="button"
            aria-label="Đóng menu"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={16} strokeWidth={1.5} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Điều hướng chính">
          <button
            type="button"
            className={`nav-btn ${activeView === "checker" ? "active" : ""}`}
            onClick={() => {
              onChangeView("checker");
              setSidebarOpen(false);
            }}
          >
            <MessageSquare size={15} strokeWidth={1.5} />
            <span>Kiểm tra tương tác</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${activeView === "directory" ? "active" : ""}`}
            onClick={() => {
              onChangeView("directory");
              setSidebarOpen(false);
            }}
          >
            <BookOpen size={15} strokeWidth={1.5} />
            <span>Tra cứu thuốc VN</span>
          </button>
          <button
            type="button"
            className={`nav-btn ${activeView === "cabinet" ? "active" : ""}`}
            onClick={() => {
              onChangeView("cabinet");
              setSidebarOpen(false);
            }}
          >
            <Pill size={15} strokeWidth={1.5} />
            <span>Tủ thuốc cá nhân</span>
            {cabinetActiveCount > 0 && (
              <span className="nav-badge mono">{cabinetActiveCount}</span>
            )}
          </button>
        </nav>

        <div className="sidebar-divider" />

        <button className="new-chat-btn" type="button" onClick={onNewSession}>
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

        <div className="sidebar-filter-row" role="tablist" aria-label="Lọc lịch sử phiên">
          {[
            { id: "all", label: "Tất cả" },
            { id: "risk", label: "Cảnh báo" },
            { id: "pinned", label: "Đã ghim" },
          ].map((f) => (
            <button
              key={f.id}
              type="button"
              role="tab"
              aria-selected={historyFilter === f.id}
              className={`sidebar-filter-chip ${historyFilter === f.id ? "active" : ""}`}
              onClick={() => setHistoryFilter(f.id)}
            >
              {f.label}
            </button>
          ))}
        </div>

        <div className="sidebar-scroll">
          <div className="sidebar-label">Lịch sử ({filteredSessions.length})</div>
          <div className="sidebar-list">
            {filteredSessions.length === 0 ? (
              <div className="sidebar-empty">Không có phiên phù hợp.</div>
            ) : (
              filteredSessions.map((s) => {
                const isEditing = editingSessionId === s.id;
                const isActive = activeView === "checker" && s.id === activeSessionId;
                const highRisk = sessionHasHighRisk(s);
                return (
                  <div
                    key={s.id}
                    role="button"
                    tabIndex={0}
                    className={`sidebar-item ${isActive ? "active" : ""}`}
                    onClick={() => {
                      if (isEditing) return;
                      onSelectSession(s.id);
                      setSidebarOpen(false);
                    }}
                    onKeyDown={(e) => {
                      if (!isEditing && e.key === "Enter") onSelectSession(s.id);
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
                        onBlur={() => commitRename(s.id)}
                        onKeyDown={(e) => {
                          e.stopPropagation();
                          if (e.key === "Enter") commitRename(s.id);
                          if (e.key === "Escape") {
                            setEditingSessionId(null);
                            setEditingTitle("");
                          }
                        }}
                      />
                    ) : (
                      <>
                        {highRisk && (
                          <span
                            className="risk-dot"
                            title="Phiên có cảnh báo nghiêm trọng hoặc trùng hoạt chất"
                          />
                        )}
                        {s.pinned && (
                          <Pin
                            size={11}
                            strokeWidth={1.6}
                            className="pin-inline-icon"
                            aria-label="Đã ghim"
                          />
                        )}
                        <span className="sidebar-item-text">{s.title}</span>
                        <span className="sidebar-item-actions">
                          <span
                            className={`sidebar-item-act ${s.pinned ? "pinned" : ""}`}
                            title={s.pinned ? "Bỏ ghim" : "Ghim phiên"}
                            onClick={(e) => {
                              e.stopPropagation();
                              onTogglePinSession(s.id);
                            }}
                          >
                            <Pin size={12} strokeWidth={1.5} />
                          </span>
                          <span
                            className="sidebar-item-act"
                            title="Đổi tên phiên"
                            onClick={(e) => startRename(e, s)}
                          >
                            <Pencil size={12} strokeWidth={1.5} />
                          </span>
                          <span
                            className="sidebar-item-act"
                            title="Xóa phiên"
                            onClick={(e) => onDeleteSession(e, s.id)}
                          >
                            <Trash2 size={12} strokeWidth={1.5} />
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
          {user && !entitlements?.is_plus && (
            <button type="button" className="sidebar-upgrade-btn" onClick={onOpenUpgrade}>
              <Sparkles size={13} strokeWidth={1.6} />
              <span>Nâng cấp Plus</span>
            </button>
          )}

          <button type="button" className="sidebar-about-btn" onClick={onOpenAbout}>
            <Info size={13} strokeWidth={1.5} />
            <span>Nguồn dữ liệu &amp; Miễn trừ</span>
          </button>

          {user ? (
            <div className="account-row">
              <button type="button" className="account-trigger" onClick={onOpenSettings}>
                {user.picture ? (
                  <img src={user.picture} alt={user.name} className="account-avatar" />
                ) : (
                  <span className="account-avatar-fallback">
                    <User size={14} strokeWidth={1.5} />
                  </span>
                )}
                <div className="account-info">
                  <div className="account-name" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <span>{user.name}</span>
                    {entitlements?.is_plus && <span className="tag tag-ml tag-xs">PLUS</span>}
                  </div>
                  <div className="account-sub">{user.email}</div>
                </div>
              </button>
              <button
                type="button"
                className="icon-btn"
                title="Tài khoản & Cài đặt"
                aria-label="Mở Tài khoản và Cài đặt"
                onClick={onOpenSettings}
              >
                <Settings size={15} strokeWidth={1.5} />
              </button>
            </div>
          ) : (
            <div className="account-row">
              <button
                type="button"
                className="account-trigger"
                onClick={onOpenLogin}
              >
                <span className="account-avatar-fallback">
                  <User size={14} strokeWidth={1.5} />
                </span>
                <div className="account-info">
                  <div className="account-name">Đăng nhập</div>
                  <div className="account-sub">Tài khoản Google</div>
                </div>
              </button>
              <button
                type="button"
                className="icon-btn"
                title="Cài đặt"
                aria-label="Mở Cài đặt"
                onClick={onOpenSettings}
              >
                <Settings size={15} strokeWidth={1.5} />
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
