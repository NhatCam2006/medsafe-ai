import React from "react";
import { ShieldAlert, X } from "lucide-react";

export default function AboutModal({ open, onClose, health }) {
  if (!open) return null;
  const d = health?.data;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel about-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="about-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="settings-content-head">
          <div>
            <h2 id="about-modal-title" className="settings-page-title">
              Nguồn dữ liệu &amp; Miễn trừ trách nhiệm
            </h2>
            <p className="settings-page-desc">
              Minh bạch các nguồn dữ liệu y khoa đang được MedSafe AI sử dụng.
            </p>
          </div>
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>

        <div className="about-body">
          <div className="verdict solid about-warning">
            <div className="about-warning-row">
              <ShieldAlert size={16} strokeWidth={1.6} />
              <span>
                Thông tin từ MedSafe AI chỉ mang tính chất <strong>tham khảo</strong>, không thay thế chẩn đoán, kê đơn hay tư vấn của bác sĩ hoặc dược sĩ.
              </span>
            </div>
          </div>

          <div className="settings-card">
            <div className="setting-row">
              <div className="setting-row-info">
                <div className="setting-label">Danh mục thuốc Việt Nam (DAV)</div>
                <div className="setting-desc">
                  Dữ liệu số đăng ký, tên thuốc, hoạt chất, hàm lượng và trạng thái hiệu lực từ Cục Quản lý Dược.
                </div>
              </div>
              <span className="mono metric-val">{d?.vn_drugs?.toLocaleString() || "55,030"}</span>
            </div>

            <div className="setting-row">
              <div className="setting-row-info">
                <div className="setting-label">Tương tác thuốc DDInter 2.0</div>
                <div className="setting-desc">
                  Cơ sở dữ liệu tương tác cặp hoạt chất phân mức Major / Moderate / Minor / Unknown.
                </div>
              </div>
              <span className="mono metric-val">
                {d?.ddinter_pairs?.toLocaleString() || "160,235"}
              </span>
            </div>

            <div className="setting-row">
              <div className="setting-row-info">
                <div className="setting-label">Dự báo ML (cặp Unknown)</div>
                <div className="setting-desc">
                  Mô hình học máy chỉ hiển thị ước lượng tham khảo cho các cặp chưa có phân loại lâm sàng trong DDInter.
                </div>
              </div>
              <span className="mono metric-val">29,813</span>
            </div>

            <div className="setting-row">
              <div className="setting-row-info">
                <div className="setting-label">Trích dẫn OpenFDA</div>
                <div className="setting-desc">
                  Đoạn dẫn chứng y khoa phục vụ truy xuất nguồn gốc (RAG FTS5) khi phân tích.
                </div>
              </div>
              <span className="mono metric-val">{d?.rag_chunks?.toLocaleString() || "127"}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
