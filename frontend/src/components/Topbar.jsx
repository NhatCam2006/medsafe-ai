import React from "react";
import { Menu, PanelLeft, RefreshCw, Search } from "lucide-react";

export default function Topbar({
  title,
  sidebarCollapsed,
  onExpandSidebar,
  onOpenMobileSidebar,
  onOpenCommandPalette,
  healthState,
  onRetryHealth,
}) {
  return (
    <header className="topbar">
      <div className="topbar-left">
        {sidebarCollapsed && (
          <button
            className="icon-btn desktop-only"
            type="button"
            aria-label="Mở thanh bên"
            title="Mở thanh bên"
            onClick={onExpandSidebar}
          >
            <PanelLeft size={16} strokeWidth={1.5} />
          </button>
        )}
        <button
          className="icon-btn mobile-only"
          type="button"
          aria-label="Mở menu"
          onClick={onOpenMobileSidebar}
        >
          <Menu size={16} strokeWidth={1.5} />
        </button>
        <div className="topbar-title">{title}</div>
      </div>

      <div className="topbar-right">
        <button
          type="button"
          className="cmd-trigger-btn"
          onClick={onOpenCommandPalette}
          title="Tìm nhanh thuốc, phiên hoặc lệnh (Ctrl+K)"
        >
          <Search size={13} strokeWidth={1.5} />
          <span className="cmd-trigger-text">Tìm nhanh...</span>
          <span className="keycap">Ctrl K</span>
        </button>

        {healthState === "error" && (
          <button
            type="button"
            className="health-pill error"
            onClick={onRetryHealth}
            title="Bấm để kết nối lại máy chủ"
          >
            <span className="status-sq error" />
            Mất kết nối
            <RefreshCw size={11} strokeWidth={1.5} />
          </button>
        )}
      </div>
    </header>
  );
}
