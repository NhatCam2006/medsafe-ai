import React, { useState } from "react";
import { Activity, Eye, Pill, Trash2 } from "lucide-react";
import DrugAutocomplete from "../components/DrugAutocomplete.jsx";

export default function CabinetView({
  cabinet,
  settings,
  onAddDrug,
  onToggleActive,
  onUpdateNote,
  onRemoveDrug,
  onAnalyzeCabinet,
  onCheckNewWithCabinet,
  onOpenDrugDetail,
}) {
  const [testDrug, setTestDrug] = useState(null);
  const activeItems = cabinet.filter((item) => item.active !== false);

  return (
    <div className="page-scroll">
      <div className="page-inner">
        <div className="page-header">
          <div>
            <h1 className="page-title">Tủ thuốc cá nhân</h1>
            <p className="page-desc">
              Lưu các thuốc bạn hoặc người thân đang dùng hằng ngày (lưu cục bộ theo tài khoản). Chỉ cần 1 chạm để kiểm tra tương tác cả tủ hoặc khi định uống thêm thuốc mới.
            </p>
          </div>

          <button
            type="button"
            className="btn-primary"
            disabled={activeItems.length === 0}
            onClick={onAnalyzeCabinet}
          >
            <Activity size={14} strokeWidth={1.6} />
            Kiểm tra tủ thuốc ({activeItems.length})
          </button>
        </div>

        <div className="cabinet-cards-grid">
          <div className="settings-card cabinet-add-card">
            <div className="settings-group-title">Thêm thuốc đang dùng</div>
            <DrugAutocomplete
              placeholder="Tìm tên thuốc để thêm vào tủ..."
              onSelect={onAddDrug}
              showExpiredBadge={settings.showExpiredBadge}
            />
          </div>

          <div className="settings-card cabinet-add-card">
            <div className="settings-group-title">Kiểm tra khi định uống thêm thuốc mới</div>
            <div className="cabinet-test-row">
              <DrugAutocomplete
                placeholder="Chọn thuốc mới..."
                onSelect={(drug) => setTestDrug(drug)}
                showExpiredBadge={settings.showExpiredBadge}
                clearOnSelect={false}
              />
              <button
                type="button"
                className="btn-primary cabinet-test-btn"
                disabled={!testDrug || activeItems.length === 0}
                onClick={() => {
                  if (testDrug) onCheckNewWithCabinet(testDrug);
                }}
              >
                Kiểm tra với tủ
              </button>
            </div>
          </div>
        </div>

        <div className="settings-group-title" style={{ marginTop: 28, marginBottom: 10 }}>
          Danh sách thuốc trong tủ ({cabinet.length} thuốc · {activeItems.length} đang dùng)
        </div>

        {cabinet.length === 0 ? (
          <div className="hairline-panel page-empty">
            <Pill size={20} strokeWidth={1.4} />
            <span>Tủ thuốc của bạn đang trống. Thêm thuốc ở ô phía trên hoặc từ trang Tra cứu thuốc VN.</span>
          </div>
        ) : (
          <div className="settings-card">
            {cabinet.map((item) => {
              const isActive = item.active !== false;
              return (
                <div
                  key={item.id}
                  className={`cabinet-row ${isActive ? "" : "paused"}`}
                >
                  <button
                    type="button"
                    role="switch"
                    aria-checked={isActive}
                    className={`toggle-switch ${isActive ? "on" : ""}`}
                    title={isActive ? "Đang dùng (bấm để tạm ngưng)" : "Tạm ngưng (bấm để bật lại)"}
                    onClick={() => onToggleActive(item.id)}
                  >
                    <span className="toggle-thumb" />
                  </button>

                  <div className="cabinet-row-main">
                    <div className="cand-title">
                      <span>{item.ten_thuoc_short}</span>
                      {item.is_herbal && <span className="tag tag-outline">Đông dược</span>}
                      {settings.showExpiredBadge && item.is_het_han && (
                        <span className="tag tag-quiet">Hết hạn SĐK</span>
                      )}
                      {!isActive && <span className="tag tag-quiet">Tạm ngưng</span>}
                    </div>
                    <div className="cand-sub">
                      {item.hoat_chat_raw || "Không rõ hoạt chất"}
                      {item.ham_luong ? ` · ${item.ham_luong}` : ""}
                    </div>
                    <input
                      type="text"
                      className="cabinet-note-input"
                      value={item.note || ""}
                      onChange={(e) => onUpdateNote(item.id, e.target.value)}
                      placeholder="Ghi chú liều dùng (VD: sáng 1 viên sau ăn)..."
                      aria-label={`Ghi chú cho ${item.ten_thuoc_short}`}
                    />
                  </div>

                  <div className="cabinet-row-actions">
                    <button
                      type="button"
                      className="icon-btn"
                      title="Xem chi tiết thuốc"
                      aria-label={`Xem chi tiết ${item.ten_thuoc_short}`}
                      onClick={() => onOpenDrugDetail(item.id)}
                    >
                      <Eye size={15} strokeWidth={1.5} />
                    </button>
                    <button
                      type="button"
                      className="icon-btn icon-btn-danger"
                      title="Xóa khỏi tủ thuốc"
                      aria-label={`Xóa ${item.ten_thuoc_short}`}
                      onClick={() => onRemoveDrug(item.id)}
                    >
                      <Trash2 size={15} strokeWidth={1.5} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
