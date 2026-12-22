import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  CreditCard,
  Database,
  Download,
  LogOut,
  Monitor,
  Moon,
  Palette,
  RefreshCw,
  RotateCcw,
  Search,
  Settings,
  SlidersHorizontal,
  Sun,
  Trash2,
  Upload,
  User,
  X,
} from "lucide-react";
import BillingTab from "./BillingTab.jsx";
import {
  DEFAULT_SETTINGS,
  getCabinetKey,
  getSessionKey,
  getStorageSizeKb,
} from "../utils/storage.js";

const SETTINGS_TABS = [
  {
    id: "general",
    label: "Chung",
    desc: "Cấu hình hành vi ô nhập liệu, hiển thị dẫn chứng và thao tác nhanh.",
    icon: SlidersHorizontal,
  },
  {
    id: "appearance",
    label: "Giao diện",
    desc: "Tùy chỉnh màu nền và cỡ chữ đọc kết quả phân tích thuốc.",
    icon: Palette,
  },
  {
    id: "analysis",
    label: "Phân tích",
    desc: "Điều chỉnh chế độ diễn giải AI, dự báo ML và nhãn cảnh báo thuốc.",
    icon: Activity,
  },
  {
    id: "data",
    label: "Dữ liệu",
    desc: "Quản lý lịch sử phiên, tủ thuốc cá nhân, sao lưu JSON và khôi phục.",
    icon: Database,
  },
  {
    id: "billing",
    label: "Gói dịch vụ",
    desc: "Xem hạn mức hôm nay, nâng cấp MedSafe Plus và lịch sử đơn hàng VietQR.",
    icon: CreditCard,
  },
  {
    id: "account",
    label: "Tài khoản",
    desc: "Thông tin tài khoản Google hoặc chế độ khách trên trình duyệt này.",
    icon: User,
  },
  {
    id: "system",
    label: "Hệ thống",
    desc: "Trạng thái kết nối máy chủ và dữ liệu y khoa đang được nạp.",
    icon: Settings,
  },
];

export default function SettingsModal({
  open,
  onClose,
  settings,
  setSettings,
  sidebarCollapsed,
  setSidebarCollapsed,
  user,
  entitlements,
  onOpenUpgrade,
  onLogout,
  sessionsCount,
  cabinetCount,
  health,
  onCheckHealth,
  onExportAll,
  onImportAll,
  onClearAllSessions,
  importStatus,
  setImportStatus,
}) {
  const [settingsTab, setSettingsTab] = useState("general");
  const [settingsSearch, setSettingsSearch] = useState("");
  const [confirmClearAll, setConfirmClearAll] = useState(false);
  const importInputRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    setConfirmClearAll(false);
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        onClose();
        setConfirmClearAll(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const activeTabMeta = SETTINGS_TABS.find((t) => t.id === settingsTab) || SETTINGS_TABS[0];
  const q = settingsSearch.trim().toLowerCase();
  const visibleTabs = q
    ? SETTINGS_TABS.filter(
        (t) =>
          t.label.toLowerCase().includes(q) || t.desc.toLowerCase().includes(q)
      )
    : SETTINGS_TABS;

  return (
    <div
      className="modal-backdrop"
      onClick={() => {
        onClose();
        setConfirmClearAll(false);
      }}
    >
      <div
        className="modal-panel modal-panel-fixed"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <aside className="settings-nav">
          <div className="settings-search">
            <Search size={14} strokeWidth={1.5} className="sidebar-search-icon" />
            <input
              type="text"
              value={settingsSearch}
              onChange={(e) => setSettingsSearch(e.target.value)}
              placeholder="Tìm cài đặt..."
              aria-label="Tìm cài đặt"
            />
          </div>

          <div className="settings-nav-section-label">Cài đặt</div>
          <nav className="settings-tab-list" aria-label="Danh mục cài đặt">
            {visibleTabs.map((tab) => {
              const Icon = tab.icon;
              const active = settingsTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  className={`settings-tab-btn ${active ? "active" : ""}`}
                  onClick={() => {
                    setSettingsTab(tab.id);
                    setConfirmClearAll(false);
                  }}
                >
                  <Icon size={15} strokeWidth={1.5} />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="settings-nav-footer">
            <button
              type="button"
              className="settings-account-chip"
              onClick={() => setSettingsTab("account")}
            >
              {user?.picture ? (
                <img src={user.picture} alt={user.name} className="account-avatar" />
              ) : (
                <span className="account-avatar-fallback">
                  <User size={14} strokeWidth={1.5} />
                </span>
              )}
              <div className="account-info">
                <div className="account-name">
                  {user ? user.name : "Chế độ khách"}
                </div>
                <div className="account-sub">
                  {user ? user.email : "Lưu cục bộ"}
                </div>
              </div>
            </button>
          </div>
        </aside>

        <div className="settings-content">
          <div className="settings-content-head">
            <div>
              <h2 id="settings-modal-title" className="settings-page-title">
                {activeTabMeta.label}
              </h2>
              <p className="settings-page-desc">{activeTabMeta.desc}</p>
            </div>
            <button
              type="button"
              className="icon-btn"
              aria-label="Đóng"
              onClick={() => {
                onClose();
                setConfirmClearAll(false);
              }}
            >
              <X size={18} strokeWidth={1.5} />
            </button>
          </div>

          <div className="settings-content-body">
            {settingsTab === "general" && (
              <>
                <div className="settings-group">
                  <div className="settings-group-title">Ô nhập liệu</div>
                  <div className="settings-card">
                    <div className="setting-row">
                      <div className="setting-row-info">
                        <div className="setting-label">Phím gửi câu hỏi</div>
                        <div className="setting-desc">
                          Chọn tổ hợp phím dùng để gửi danh sách thuốc.
                        </div>
                      </div>
                      <div className="segmented">
                        {[
                          { value: "enter", label: "Enter" },
                          { value: "ctrl_enter", label: "Ctrl+Enter" },
                        ].map((opt) => (
                          <button
                            key={opt.value}
                            type="button"
                            className={`seg-btn ${settings.sendKey === opt.value ? "active" : ""}`}
                            onClick={() =>
                              setSettings((prev) => ({ ...prev, sendKey: opt.value }))
                            }
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="settings-group">
                  <div className="settings-group-title">Hiển thị</div>
                  <div className="settings-card">
                    <div className="setting-row">
                      <div className="setting-row-info">
                        <div className="setting-label">Tự mở dẫn chứng y khoa</div>
                        <div className="setting-desc">
                          Hiển thị sẵn trích dẫn nguồn sau khi hoàn tất phân tích.
                        </div>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={settings.autoOpenEvidence}
                        className={`toggle-switch ${settings.autoOpenEvidence ? "on" : ""}`}
                        onClick={() =>
                          setSettings((prev) => ({
                            ...prev,
                            autoOpenEvidence: !prev.autoOpenEvidence,
                          }))
                        }
                      >
                        <span className="toggle-thumb" />
                      </button>
                    </div>

                    <div className="setting-row">
                      <div className="setting-row-info">
                        <div className="setting-label">Thu gọn thanh bên</div>
                        <div className="setting-desc">
                          Ẩn danh sách lịch sử để mở rộng không gian đọc kết quả.
                        </div>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={sidebarCollapsed}
                        className={`toggle-switch ${sidebarCollapsed ? "on" : ""}`}
                        onClick={() => setSidebarCollapsed((v) => !v)}
                      >
                        <span className="toggle-thumb" />
                      </button>
                    </div>
                  </div>
                </div>
              </>
            )}

            {settingsTab === "appearance" && (
              <>
                <div className="settings-group">
                  <div className="settings-group-title">Chủ đề màu sắc</div>
                  <div className="theme-tile-grid">
                    {[
                      {
                        value: "dark",
                        label: "Tối",
                        desc: "Nền Obsidian dịu mắt khi dùng lâu.",
                        icon: Moon,
                      },
                      {
                        value: "light",
                        label: "Sáng",
                        desc: "Nền sáng rõ nét phù hợp ban ngày.",
                        icon: Sun,
                      },
                      {
                        value: "system",
                        label: "Hệ thống",
                        desc: "Tự động theo cài đặt thiết bị.",
                        icon: Monitor,
                      },
                    ].map((opt) => {
                      const Icon = opt.icon;
                      const active = settings.theme === opt.value;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          className={`theme-tile ${active ? "active" : ""}`}
                          onClick={() =>
                            setSettings((prev) => ({ ...prev, theme: opt.value }))
                          }
                        >
                          <Icon size={18} strokeWidth={1.5} />
                          <div className="theme-tile-label">{opt.label}</div>
                          <div className="theme-tile-desc">{opt.desc}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="settings-group">
                  <div className="settings-group-title">Typography</div>
                  <div className="settings-card">
                    <div className="setting-row">
                      <div className="setting-row-info">
                        <div className="setting-label">Cỡ chữ đọc kết quả</div>
                        <div className="setting-desc">
                          Áp dụng đồng bộ cho câu hỏi, câu trả lời và ô nhập.
                        </div>
                      </div>
                      <div className="segmented">
                        {[
                          { value: "sm", label: "Nhỏ" },
                          { value: "md", label: "Vừa" },
                          { value: "lg", label: "Lớn" },
                        ].map((opt) => (
                          <button
                            key={opt.value}
                            type="button"
                            className={`seg-btn ${settings.fontSize === opt.value ? "active" : ""}`}
                            onClick={() =>
                              setSettings((prev) => ({ ...prev, fontSize: opt.value }))
                            }
                          >
                            {opt.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </>
            )}

            {settingsTab === "analysis" && (
              <div className="settings-group">
                <div className="settings-group-title">Kiểm tra &amp; Cảnh báo</div>
                <div className="settings-card">
                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Diễn giải tiếng Việt bằng AI</div>
                      <div className="setting-desc">
                        Tắt để trả tóm tắt trực tiếp từ dữ liệu nhanh hơn, không gọi Groq AI.
                      </div>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={settings.includeAi}
                      className={`toggle-switch ${settings.includeAi ? "on" : ""}`}
                      onClick={() =>
                        setSettings((prev) => ({
                          ...prev,
                          includeAi: !prev.includeAi,
                        }))
                      }
                    >
                      <span className="toggle-thumb" />
                    </button>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Dự báo ML tham khảo</div>
                      <div className="setting-desc">
                        Hiện ước lượng LightGBM cho cặp chưa có dữ liệu.
                      </div>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={settings.showMlPredictions}
                      className={`toggle-switch ${settings.showMlPredictions ? "on" : ""}`}
                      onClick={() =>
                        setSettings((prev) => ({
                          ...prev,
                          showMlPredictions: !prev.showMlPredictions,
                        }))
                      }
                    >
                      <span className="toggle-thumb" />
                    </button>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Nhãn thuốc hết hạn SĐK</div>
                      <div className="setting-desc">
                        Cảnh báo thuốc có số đăng ký hết hạn ở bước xác nhận và tra cứu.
                      </div>
                    </div>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={settings.showExpiredBadge}
                      className={`toggle-switch ${settings.showExpiredBadge ? "on" : ""}`}
                      onClick={() =>
                        setSettings((prev) => ({
                          ...prev,
                          showExpiredBadge: !prev.showExpiredBadge,
                        }))
                      }
                    >
                      <span className="toggle-thumb" />
                    </button>
                  </div>
                </div>
              </div>
            )}

            {settingsTab === "data" && (
              <div className="settings-group">
                <div className="settings-group-title">Lưu trữ &amp; Sao lưu</div>
                <div className="settings-card">
                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Giới hạn phiên lưu tối đa</div>
                      <div className="setting-desc">
                        Các phiên cũ vượt giới hạn sẽ tự cắt bớt khi lưu.
                      </div>
                    </div>
                    <div className="segmented">
                      {[20, 50, 100].map((num) => (
                        <button
                          key={num}
                          type="button"
                          className={`seg-btn ${settings.maxSessions === num ? "active" : ""}`}
                          onClick={() =>
                            setSettings((prev) => ({ ...prev, maxSessions: num }))
                          }
                        >
                          {num}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Sao lưu &amp; khôi phục toàn bộ</div>
                      <div className="setting-desc">
                        Xuất hoặc nhập tệp JSON gồm lịch sử phiên và tủ thuốc cá nhân.
                      </div>
                    </div>
                    <div className="modal-data-actions">
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={onExportAll}
                      >
                        <Download size={13} strokeWidth={1.5} />
                        Xuất JSON
                      </button>
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={() => importInputRef.current?.click()}
                      >
                        <Upload size={13} strokeWidth={1.5} />
                        Nhập JSON
                      </button>
                      <input
                        ref={importInputRef}
                        type="file"
                        accept="application/json,.json"
                        style={{ display: "none" }}
                        onChange={onImportAll}
                      />
                    </div>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Khôi phục cài đặt mặc định</div>
                      <div className="setting-desc">
                        Không ảnh hưởng đến lịch sử phiên hay tủ thuốc cá nhân.
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn-link btn-with-icon"
                      onClick={() => {
                        setSettings({ ...DEFAULT_SETTINGS });
                        setImportStatus({
                          type: "ok",
                          text: "Đã khôi phục cài đặt về mặc định.",
                        });
                      }}
                    >
                      <RotateCcw size={13} strokeWidth={1.5} />
                      Đặt lại
                    </button>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Xóa toàn bộ lịch sử</div>
                      <div className="setting-desc">
                        Xóa vĩnh viễn tất cả phiên của tài khoản hiện tại.
                      </div>
                    </div>
                    {!confirmClearAll ? (
                      <button
                        type="button"
                        className="btn-link btn-danger btn-with-icon"
                        onClick={() => setConfirmClearAll(true)}
                      >
                        <Trash2 size={13} strokeWidth={1.5} />
                        Xóa tất cả
                      </button>
                    ) : (
                      <div className="confirm-inline">
                        <button
                          type="button"
                          className="btn-link btn-danger-solid"
                          onClick={() => {
                            onClearAllSessions();
                            setConfirmClearAll(false);
                          }}
                        >
                          Xác nhận xóa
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
                </div>

                {importStatus && (
                  <div className={`modal-status ${importStatus.type}`}>
                    {importStatus.text}
                  </div>
                )}
              </div>
            )}

            {settingsTab === "billing" && (
              <BillingTab
                user={user}
                entitlements={entitlements}
                onOpenUpgrade={onOpenUpgrade}
              />
            )}

            {settingsTab === "account" && (
              <div className="settings-group">
                <div className="settings-group-title">Hồ sơ hiện tại</div>
                <div className="settings-card">
                  <div className="setting-row">
                    <div className="modal-account-left">
                      {user?.picture ? (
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
                        <div className="account-name">
                          {user ? user.name : "Chế độ khách"}
                        </div>
                        <div className="account-sub">
                          {user
                            ? user.email
                            : "Đăng nhập Google ở thanh bên để tách dữ liệu riêng"}
                        </div>
                      </div>
                    </div>
                    {user && (
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={onLogout}
                      >
                        <LogOut size={13} strokeWidth={1.5} />
                        Đăng xuất
                      </button>
                    )}
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Số phiên đã lưu</div>
                      <div className="setting-desc">
                        Tách biệt theo tài khoản trên trình duyệt này.
                      </div>
                    </div>
                    <span className="mono metric-val">{sessionsCount}</span>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Thuốc trong tủ cá nhân</div>
                      <div className="setting-desc">
                        Dùng để kiểm tra nhanh tương tác hằng ngày.
                      </div>
                    </div>
                    <span className="mono metric-val">{cabinetCount}</span>
                  </div>

                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Dung lượng localStorage</div>
                      <div className="setting-desc">
                        Tổng bộ nhớ lịch sử và tủ thuốc của tài khoản hiện tại.
                      </div>
                    </div>
                    <span className="mono metric-val">
                      {getStorageSizeKb(getSessionKey(user), getCabinetKey(user))} KB
                    </span>
                  </div>
                </div>
              </div>
            )}

            {settingsTab === "system" && (
              <div className="settings-group">
                <div className="settings-group-title">Máy chủ &amp; Cơ sở dữ liệu</div>
                <div className="settings-card">
                  <div className="setting-row">
                    <div className="setting-row-info">
                      <div className="setting-label">Trạng thái kết nối</div>
                      <div className="setting-desc">
                        Kiểm tra trực tiếp từ máy chủ API.
                      </div>
                    </div>
                    <div className="modal-data-actions">
                      <span className="status-inline">
                        <span
                          className={`status-sq ${
                            health.state === "ok"
                              ? "ok"
                              : health.state === "error"
                              ? "error"
                              : "muted"
                          }`}
                        />
                        {health.state === "ok"
                          ? "Sẵn sàng"
                          : health.state === "loading"
                          ? "Đang kết nối"
                          : "Mất kết nối"}
                      </span>
                      <button
                        type="button"
                        className="btn-link btn-with-icon"
                        onClick={onCheckHealth}
                      >
                        <RefreshCw size={13} strokeWidth={1.5} />
                        Kiểm tra lại
                      </button>
                    </div>
                  </div>

                  <div className="setting-row">
                    <div className="setting-label">Cơ sở dữ liệu thuốc Việt Nam</div>
                    <span className="mono metric-val">
                      {health.data?.vn_drugs?.toLocaleString() || "—"}
                    </span>
                  </div>

                  <div className="setting-row">
                    <div className="setting-label">Cặp tương tác DDInter 2.0</div>
                    <span className="mono metric-val">
                      {health.data?.ddinter_pairs?.toLocaleString() || "—"}
                    </span>
                  </div>

                  <div className="setting-row">
                    <div className="setting-label">Tài liệu dẫn chứng</div>
                    <span className="mono metric-val">
                      {health.data?.rag_chunks?.toLocaleString() || "—"}
                    </span>
                  </div>

                  <div className="setting-row">
                    <div className="setting-label">Mô hình AI</div>
                    <span className="mono metric-val">
                      {health.data?.ai_configured
                        ? health.data.ai_model
                        : "Chưa cấu hình"}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
