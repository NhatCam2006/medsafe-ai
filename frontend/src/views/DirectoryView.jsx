import React, { useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  Check,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Pill,
  Plus,
  Search,
  X,
} from "lucide-react";
import { getDrugDetail, searchDrugs } from "../api.js";

export default function DirectoryView({
  selectedDrugId,
  setSelectedDrugId,
  settings,
  cabinetIds,
  onAddToCabinet,
  onCheckDrug,
}) {
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [drugType, setDrugType] = useState("all"); // all | western | herbal
  const [activeOnly, setActiveOnly] = useState(true);
  const [page, setPage] = useState(1);

  const [data, setData] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedQuery(query.trim());
      setPage(1);
    }, 240);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    searchDrugs(
      {
        q: debouncedQuery,
        page,
        limit: 20,
        drugType,
        activeOnly,
      },
      controller.signal
    )
      .then((res) => setData(res))
      .catch((err) => {
        if (err.name !== "AbortError") setError(err.message || "Không tải được danh mục thuốc.");
      })
      .finally(() => setLoading(false));

    return () => controller.abort();
  }, [debouncedQuery, page, drugType, activeOnly]);

  useEffect(() => {
    if (!selectedDrugId) {
      setDetail(null);
      setDetailError("");
      return;
    }
    const controller = new AbortController();
    setDetailLoading(true);
    setDetailError("");
    getDrugDetail(selectedDrugId, controller.signal)
      .then((res) => setDetail(res))
      .catch((err) => {
        if (err.name !== "AbortError") {
          setDetailError(err.message || "Không tải được thông tin thuốc.");
          setDetail(null);
        }
      })
      .finally(() => setDetailLoading(false));
    return () => controller.abort();
  }, [selectedDrugId]);

  return (
    <div className="page-scroll">
      <div className="page-inner">
        <div className="page-header">
          <div>
            <h1 className="page-title">Tra cứu Danh mục Thuốc Việt Nam</h1>
            <p className="page-desc">
              Dữ liệu Cục Quản lý Dược (DAV) kết nối trực tiếp với cơ sở dữ liệu tương tác DDInter 2.0 và dẫn chứng OpenFDA.
            </p>
          </div>
          <div className="page-stat mono" style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            {loading && <Loader2 size={12} strokeWidth={1.6} className="spin" />}
            <span>{loading ? "Đang tải..." : `${data.total.toLocaleString()} kết quả`}</span>
          </div>
        </div>

        <div className="directory-toolbar">
          <div className="directory-search">
            <Search size={15} strokeWidth={1.5} className="ac-icon" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm theo tên thuốc, hoạt chất hoặc số đăng ký (VD: Panadol, Paracetamol, VN-)..."
              aria-label="Tìm kiếm thuốc trong danh mục"
            />
            {query && (
              <button
                type="button"
                className="ac-clear"
                aria-label="Xóa từ khóa"
                onClick={() => setQuery("")}
              >
                <X size={14} strokeWidth={1.5} />
              </button>
            )}
          </div>

          <div className="directory-filters">
            <div className="segmented segmented-sm">
              {[
                { id: "all", label: "Tất cả" },
                { id: "western", label: "Tây y" },
                { id: "herbal", label: "Đông dược" },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`seg-btn ${drugType === opt.id ? "active" : ""}`}
                  onClick={() => {
                    setDrugType(opt.id);
                    setPage(1);
                  }}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            <label className="check-pill">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(e) => {
                  setActiveOnly(e.target.checked);
                  setPage(1);
                }}
              />
              <span>Ẩn thuốc hết hạn SĐK</span>
            </label>
          </div>
        </div>

        {error && (
          <div className="verdict solid" style={{ marginBottom: 16 }}>
            {error}
          </div>
        )}

        <div className={`directory-table-wrap ${loading ? "is-loading" : ""}`}>
          {loading && <div className="directory-loading-bar" aria-hidden="true" />}
          {loading && data.items.length === 0 ? (
            <div className="page-empty">
              <Loader2 size={20} className="spin" />
              <span>Đang tải danh mục thuốc...</span>
            </div>
          ) : data.items.length === 0 ? (
            <div className="page-empty">Không tìm thấy thuốc phù hợp với bộ lọc hiện tại.</div>
          ) : (
            <table className="drug-table">
              <thead>
                <tr>
                  <th>Tên thuốc</th>
                  <th>Hoạt chất</th>
                  <th className="col-hide-md">Số đăng ký</th>
                  <th>Phân loại</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => {
                  const inCabinet = cabinetIds.has(item.id);
                  return (
                    <tr
                      key={item.id}
                      className={selectedDrugId === item.id ? "selected" : ""}
                      onClick={() => setSelectedDrugId(item.id)}
                    >
                      <td className="drug-table-name">
                        <div>{item.ten_thuoc_short}</div>
                        {settings.showExpiredBadge && item.is_het_han && (
                          <span className="tag tag-quiet">Hết hạn SĐK</span>
                        )}
                      </td>
                      <td className="drug-table-sub">
                        <div>{item.hoat_chat_raw || "—"}</div>
                        {item.ham_luong && (
                          <div className="drug-table-dosage">{item.ham_luong}</div>
                        )}
                      </td>
                      <td className="mono drug-table-sdk col-hide-md">{item.so_dang_ky || "—"}</td>
                      <td>
                        <span className={`tag ${item.is_herbal ? "tag-outline" : "tag-quiet"}`}>
                          {item.is_herbal ? "Đông dược" : "Tây y"}
                        </span>
                      </td>
                      <td
                        className="drug-table-act"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          className="btn-link btn-with-icon"
                          disabled={inCabinet}
                          onClick={() => onAddToCabinet(item)}
                        >
                          {inCabinet ? (
                            <>
                              <Check size={12} strokeWidth={1.6} />
                              Đã lưu
                            </>
                          ) : (
                            <>
                              <Plus size={12} strokeWidth={1.6} />
                              Tủ thuốc
                            </>
                          )}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        <div className="pagination-bar">
          <button
            type="button"
            className="btn-link btn-with-icon"
            disabled={page <= 1 || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft size={14} strokeWidth={1.5} />
            Trang trước
          </button>
          <span className="mono section-meta">
            Trang {data.page} / {data.total_pages.toLocaleString()}
          </span>
          <button
            type="button"
            className="btn-link btn-with-icon"
            disabled={page >= data.total_pages || loading}
            onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
          >
            Trang sau
            <ChevronRight size={14} strokeWidth={1.5} />
          </button>
        </div>
      </div>

      {selectedDrugId && (
        <div className="drawer-backdrop" onClick={() => setSelectedDrugId(null)}>
          <aside
            className="detail-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Chi tiết thuốc"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="detail-drawer-head">
              <div>
                <div className="detail-kicker">Chi tiết thuốc (DAV)</div>
                <h2 className="detail-title">
                  {detail?.ten_thuoc_short || (detailLoading ? "Đang tải..." : "Không tìm thấy")}
                </h2>
              </div>
              <button
                type="button"
                className="icon-btn"
                aria-label="Đóng chi tiết"
                onClick={() => setSelectedDrugId(null)}
              >
                <X size={18} strokeWidth={1.5} />
              </button>
            </div>

            <div className="detail-drawer-body">
              {detailLoading ? (
                <div className="page-empty">
                  <Loader2 size={20} className="spin" />
                  <span>Đang tải hồ sơ thuốc...</span>
                </div>
              ) : detailError ? (
                <div className="verdict solid">{detailError}</div>
              ) : detail ? (
                <>
                  <div className="detail-actions-row">
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => onCheckDrug(detail)}
                    >
                      <Activity size={14} strokeWidth={1.6} />
                      Kiểm tra tương tác
                    </button>
                    <button
                      type="button"
                      className="btn-link btn-with-icon"
                      disabled={cabinetIds.has(detail.id)}
                      onClick={() => onAddToCabinet(detail)}
                    >
                      {cabinetIds.has(detail.id) ? (
                        <>
                          <Check size={13} strokeWidth={1.6} />
                          Đã trong tủ thuốc
                        </>
                      ) : (
                        <>
                          <Plus size={13} strokeWidth={1.6} />
                          Thêm vào tủ thuốc
                        </>
                      )}
                    </button>
                  </div>

                  <div className="detail-tags">
                    <span className={`tag ${detail.is_herbal ? "tag-outline" : "tag-quiet"}`}>
                      {detail.is_herbal ? "Đông dược / Dược liệu" : "Thuốc Tây y"}
                    </span>
                    <span className={`tag ${detail.is_het_han ? "tag-solid" : "tag-quiet"}`}>
                      {detail.is_het_han ? "Hết hạn SĐK" : "Còn hiệu lực"}
                    </span>
                  </div>

                  <div className="settings-card">
                    <div className="detail-kv">
                      <span>Tên đầy đủ</span>
                      <strong>{detail.ten_thuoc}</strong>
                    </div>
                    <div className="detail-kv">
                      <span>Số đăng ký</span>
                      <span className="mono">{detail.so_dang_ky || "—"}</span>
                    </div>
                    <div className="detail-kv">
                      <span>Hoạt chất</span>
                      <span>{detail.hoat_chat_raw || "—"}</span>
                    </div>
                    <div className="detail-kv">
                      <span>Hàm lượng</span>
                      <span>{detail.ham_luong || "—"}</span>
                    </div>
                    <div className="detail-kv">
                      <span>Dạng bào chế</span>
                      <span>{detail.dang_bao_che || "—"}</span>
                    </div>
                  </div>

                  <div className="detail-section">
                    <div className="settings-group-title">
                      Tương tác ghi nhận (DDInter 2.0)
                    </div>
                    {detail.interaction_summary.total === 0 ? (
                      <div className="detail-muted">
                        Chưa có cặp tương tác DDInter ánh xạ cho hoạt chất của thuốc này.
                      </div>
                    ) : (
                      <>
                        <div className="detail-summary-grid">
                          <div className="detail-stat-box danger">
                            <span className="mono">{detail.interaction_summary.major}</span>
                            <span>Major</span>
                          </div>
                          <div className="detail-stat-box">
                            <span className="mono">{detail.interaction_summary.moderate}</span>
                            <span>Moderate</span>
                          </div>
                          <div className="detail-stat-box">
                            <span className="mono">{detail.interaction_summary.minor}</span>
                            <span>Minor</span>
                          </div>
                          <div className="detail-stat-box">
                            <span className="mono">{detail.interaction_summary.unknown}</span>
                            <span>Unknown</span>
                          </div>
                        </div>

                        <div className="findings-block">
                          {detail.top_interactions.map((it, idx) => (
                            <div key={idx} className="finding-row">
                              <div className="finding-row-head">
                                <span
                                  className={`tag ${
                                    it.level === "Major"
                                      ? "tag-solid"
                                      : it.level === "Moderate"
                                      ? "tag-outline"
                                      : "tag-quiet"
                                  }`}
                                >
                                  {it.level}
                                </span>
                                <span>{it.other_ingredient}</span>
                              </div>
                              <div className="finding-row-sub">{it.level_vi}</div>
                            </div>
                          ))}
                        </div>
                      </>
                    )}
                  </div>

                  {detail.same_ingredient_drugs.length > 0 && (
                    <div className="detail-section">
                      <div className="settings-group-title">
                        Thuốc cùng hoạt chất chính ({detail.same_ingredient_drugs.length})
                      </div>
                      <div className="detail-chip-list">
                        {detail.same_ingredient_drugs.map((s) => (
                          <button
                            key={s.id}
                            type="button"
                            className="analyzed-drug-pill"
                            onClick={() => setSelectedDrugId(s.id)}
                          >
                            <Pill size={12} strokeWidth={1.5} />
                            <span>{s.ten_thuoc_short}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {detail.evidence.length > 0 && (
                    <div className="detail-section">
                      <div className="settings-group-title">
                        <BookOpen size={13} strokeWidth={1.5} /> Tài liệu OpenFDA (
                        {detail.evidence.length})
                      </div>
                      <div className="evidence-body" style={{ padding: 0, borderTop: "none" }}>
                        {detail.evidence.map((ev, i) => (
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
                    </div>
                  )}
                </>
              ) : null}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
