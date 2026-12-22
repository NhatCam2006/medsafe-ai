import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  ArrowUp,
  BookOpen,
  Check,
  Copy,
  Loader2,
  Pill,
  Printer,
  Square,
  X,
} from "lucide-react";
import DrugAutocomplete from "../components/DrugAutocomplete.jsx";
import {
  STATUS_LABELS,
  formatAnalysisForCopy,
  formatDateTime,
  getActiveSelectedIds,
  getInteractionCounts,
  getVerdict,
} from "../utils/format.js";

const MAX_TEXT_LENGTH = 2000;
const MAX_DRUGS = 20;

const STARTER_EXAMPLES = [
  {
    title: "Trùng hoạt chất",
    sub: "Panadol Extra + Efferalgan",
    text: "Sáng uống Panadol Extra, chiều uống thêm Efferalgan 500mg",
  },
  {
    title: "Tim mạch & giảm đau",
    sub: "Warfarin + Aspirin",
    text: "Đang uống Warfarin mỗi ngày, nay đau đầu uống thêm Aspirin 81mg",
  },
  {
    title: "Tây y & Đông dược",
    sub: "Hoạt huyết nhất nhất + Panadol",
    text: "Uống Hoạt huyết nhất nhất với Panadol cùng lúc có sao không?",
  },
];

export default function CheckerView({
  activeSession,
  input,
  setInput,
  quickDrugs,
  setQuickDrugs,
  busy,
  busyLabel,
  settings,
  isPlus,
  onOpenUpgrade,
  cabinetActiveItems,
  onSubmitText,
  onAnalyzeQuickDrugs,
  onStop,
  onSelectCandidate,
  onToggleSkipDrug,
  onAddExtraDrug,
  onReopenResolve,
  onConfirmAnalyze,
  onAddCabinetToQuick,
  onOpenDrugDetail,
  threadEndRef,
}) {
  const [copiedMsgId, setCopiedMsgId] = useState("");
  const [extraDrugInputs, setExtraDrugInputs] = useState({});
  const [addingDrugMsgId, setAddingDrugMsgId] = useState(null);
  const [extraDrugError, setExtraDrugError] = useState({});
  const [interactionFilters, setInteractionFilters] = useState({}); // msgId -> all | Major | Moderate | Minor | Unknown
  const [composerMode, setComposerMode] = useState("chat"); // chat | quick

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

  async function handleAddExtra(msgId) {
    const q = (extraDrugInputs[msgId] || "").trim();
    if (!q || addingDrugMsgId || busy) return;
    setAddingDrugMsgId(msgId);
    setExtraDrugError((prev) => ({ ...prev, [msgId]: "" }));
    const errText = await onAddExtraDrug(msgId, q);
    if (errText) {
      setExtraDrugError((prev) => ({ ...prev, [msgId]: errText }));
    } else {
      setExtraDrugInputs((prev) => ({ ...prev, [msgId]: "" }));
    }
    setAddingDrugMsgId(null);
  }

  function handleKeyDown(e) {
    if (settings.sendKey === "ctrl_enter") {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
        e.preventDefault();
        onSubmitText();
      }
      return;
    }
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      onSubmitText();
    }
  }

  function handleAddQuickDrug(drug) {
    setQuickDrugs((prev) => {
      if (prev.some((d) => d.id === drug.id)) return prev;
      if (prev.length >= MAX_DRUGS) return prev;
      return [...prev, drug];
    });
  }

  function handleRemoveQuickDrug(drugId) {
    setQuickDrugs((prev) => prev.filter((d) => d.id !== drugId));
  }

  return (
    <>
      <div className="thread-scroll">
        <div className="thread-inner">
          {activeSession.messages.length === 0 && (
            <div className="empty-state">
              <h1>Kiểm tra an toàn dùng thuốc</h1>
              <p>
                Nhập mô tả tự nhiên bằng tiếng Việt hoặc chuyển sang chế độ <strong>Chọn nhanh thuốc</strong> để gắn trực tiếp từ kho 55,030 thuốc Cục Quản lý Dược.
              </p>

              <div className="starter-grid">
                {STARTER_EXAMPLES.map((ex, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="starter-card"
                    disabled={busy}
                    onClick={() => onSubmitText(ex.text)}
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
                <div key={msg.id} className="msg-user-wrap no-print">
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
                <div key={msg.id} className="msg-assistant no-print">
                  <div className="section-bar">
                    <span className="section-kicker">Xác nhận thuốc</span>
                    <span className="section-rule" />
                    <span className="section-meta">
                      {msg.extractMode === "groq" ? "AI trích xuất" : "Tách trực tiếp"}
                      {` · ${selectedCount} đã chọn`}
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
                          onClick={() => onReopenResolve(msg.id)}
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
                                <span className="resolve-query">&ldquo;{item.query}&rdquo;</span>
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
                                    onClick={() => onToggleSkipDrug(msg.id, qIdx)}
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
                                              onSelectCandidate(msg.id, qIdx, cand.id)
                                            }
                                          />
                                          <div style={{ flex: 1, minWidth: 0 }}>
                                            <div className="cand-title">
                                              <span>{cand.ten_thuoc_short}</span>
                                              {cand.is_herbal && (
                                                <span className="tag tag-outline">Đông dược</span>
                                              )}
                                              {settings.showExpiredBadge && cand.is_het_han && (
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

                      <div className="add-drug-bar">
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
                              handleAddExtra(msg.id);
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
                          onClick={() => handleAddExtra(msg.id)}
                        >
                          {isAddingThis ? "Đang tìm..." : "+ Thêm thuốc"}
                        </button>
                      </div>
                      {extraDrugError[msg.id] && (
                        <div className="inline-error">{extraDrugError[msg.id]}</div>
                      )}

                      <div className="card-actions">
                        <span className="resolve-msg" style={{ marginBottom: 0 }}>
                          {overLimit
                            ? `Vượt giới hạn (${selectedCount}/${MAX_DRUGS} thuốc)`
                            : `Đã chọn ${selectedCount} thuốc`}
                        </span>
                        <button
                          type="button"
                          className="btn-primary"
                          disabled={busy || selectedCount === 0 || overLimit}
                          onClick={() => onConfirmAnalyze(msg)}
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
              const counts = getInteractionCounts(a);
              const activeLevelFilter = interactionFilters[msg.id] || "all";
              const filteredInteractions =
                activeLevelFilter === "all"
                  ? a.interactions
                  : a.interactions.filter((it) => it.level === activeLevelFilter);
              const isCopied = copiedMsgId === msg.id;

              return (
                <div key={msg.id} className="msg-assistant printable-report">
                  <div className="print-report-header print-only">
                    <div>
                      <div className="print-brand">MedSafe AI — Phiếu Kiểm Tra Tương Tác Thuốc</div>
                      <div className="print-meta">
                        Thời gian lập phiếu: {formatDateTime(msg.createdAt || Date.now())}
                      </div>
                    </div>
                    <div className="print-meta">
                      {a.selected_drugs.length} thuốc · {a.interactions.length} tương tác
                    </div>
                  </div>

                  <div className="section-bar">
                    <span className="section-kicker">Kết quả phân tích</span>
                    <span className="section-rule" />
                    <span className="section-meta">{a.ai_note || a.ai_mode}</span>
                  </div>

                  <div className={`verdict ${verdict.solid ? "solid" : ""}`}>
                    <div className="verdict-left">{verdict.label}</div>
                    <div className="verdict-meta">
                      {a.selected_drugs.length} thuốc · {a.duplicate_ingredients.length} trùng ·{" "}
                      {a.interactions.length} tương tác · {missingCount} thiếu dữ liệu
                    </div>
                  </div>

                  <div className="analyzed-drugs-strip">
                    {a.selected_drugs.map((d) => (
                      <button
                        key={d.id}
                        type="button"
                        className="analyzed-drug-pill"
                        onClick={() => onOpenDrugDetail(d.id)}
                        title="Xem chi tiết thuốc"
                      >
                        <Pill size={12} strokeWidth={1.5} />
                        <span>{d.ten_thuoc_short}</span>
                      </button>
                    ))}
                  </div>

                  {a.interactions.length > 0 && (
                    <div className="interaction-summary-bar no-print">
                      {[
                        { id: "all", label: `Tất cả (${a.interactions.length})` },
                        { id: "Major", label: `Major (${counts.major})`, count: counts.major },
                        {
                          id: "Moderate",
                          label: `Moderate (${counts.moderate})`,
                          count: counts.moderate,
                        },
                        { id: "Minor", label: `Minor (${counts.minor})`, count: counts.minor },
                        {
                          id: "Unknown",
                          label: `Unknown (${counts.unknown})`,
                          count: counts.unknown,
                        },
                      ]
                        .filter((f) => f.id === "all" || f.count > 0)
                        .map((f) => (
                          <button
                            key={f.id}
                            type="button"
                            className={`summary-filter-chip ${
                              activeLevelFilter === f.id ? "active" : ""
                            } ${f.id === "Major" ? "danger" : ""}`}
                            onClick={() =>
                              setInteractionFilters((prev) => ({ ...prev, [msg.id]: f.id }))
                            }
                          >
                            {f.label}
                          </button>
                        ))}
                    </div>
                  )}

                  {(a.duplicate_ingredients.length > 0 ||
                    filteredInteractions.length > 0 ||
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

                      {filteredInteractions.map((it, i) => {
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
                              {settings.showMlPredictions &&
                                it.level === "Unknown" &&
                                it.ml_pred_level && (
                                  <span className="tag tag-ml">
                                    ML THAM KHẢO: {it.ml_pred_level.toUpperCase()} ·{" "}
                                    {Math.round((it.ml_confidence || 0) * 100)}%
                                  </span>
                                )}
                              {it.level === "Unknown" && !isPlus && (
                                <button
                                  type="button"
                                  className="tag ml-lock-btn no-print"
                                  onClick={() =>
                                    onOpenUpgrade?.(
                                      "Nâng cấp MedSafe Plus để mở khóa Dự báo ML tham khảo cho các cặp Unknown."
                                    )
                                  }
                                >
                                  Dự báo ML · Plus
                                </button>
                              )}
                            </div>
                            <div className="finding-row-sub">
                              {it.level_vi}
                              {settings.showMlPredictions &&
                                it.level === "Unknown" &&
                                it.ml_pred_level && (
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
                    <span className="section-kicker">Diễn giải tiếng Việt</span>
                    <span className="section-rule" />
                    <span className="section-meta">
                      {a.ai_mode === "groq" ? "Groq AI" : "Tóm tắt tự động"}
                    </span>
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
                    <details
                      className="evidence-drawer"
                      open={settings.autoOpenEvidence}
                    >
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

                  <div className="print-report-footer print-only">
                    {!isPlus && <strong>[MedSafe AI — Bản Miễn Phí] </strong>}
                    Lưu ý: Thông tin chỉ mang tính tham khảo từ dữ liệu DAV, DDInter 2.0 và OpenFDA — không thay thế chẩn đoán hoặc tư vấn của bác sĩ/dược sĩ.
                  </div>
                </div>
              );
            }

            return null;
          })}

          {busy && (
            <div className="busy-pill-card no-print">
              <Loader2 size={22} strokeWidth={1.6} className="spin" />
              <div className="busy-pill-label">{busyLabel || "Đang xử lý..."}</div>
            </div>
          )}
          <div ref={threadEndRef} />
        </div>
      </div>

      <div className="composer-wrap no-print">
        <div className="composer-mode-row">
          <div className="segmented segmented-sm">
            <button
              type="button"
              className={`seg-btn ${composerMode === "chat" ? "active" : ""}`}
              onClick={() => setComposerMode("chat")}
            >
              Nhập tự nhiên
            </button>
            <button
              type="button"
              className={`seg-btn ${composerMode === "quick" ? "active" : ""}`}
              onClick={() => setComposerMode("quick")}
            >
              Chọn nhanh thuốc{quickDrugs.length > 0 ? ` (${quickDrugs.length})` : ""}
            </button>
          </div>

          {cabinetActiveItems.length > 0 && (
            <button
              type="button"
              className="btn-link btn-with-icon"
              disabled={busy}
              onClick={() => {
                setComposerMode("quick");
                onAddCabinetToQuick();
              }}
              title="Thêm tất cả thuốc đang dùng từ Tủ thuốc cá nhân"
            >
              <Pill size={12} strokeWidth={1.5} />
              Gộp tủ thuốc ({cabinetActiveItems.length})
            </button>
          )}
        </div>

        {composerMode === "chat" ? (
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
                ) : input.length > 1500 ? (
                  <span className="mono">
                    {input.length}/{MAX_TEXT_LENGTH}
                  </span>
                ) : null}
              </span>
              {busy ? (
                <button
                  type="button"
                  className="send-btn"
                  aria-label="Dừng xử lý"
                  title="Dừng"
                  onClick={onStop}
                >
                  <Square size={12} fill="currentColor" strokeWidth={1.5} />
                </button>
              ) : (
                <button
                  type="button"
                  className="send-btn"
                  aria-label="Gửi danh sách thuốc"
                  disabled={!input.trim()}
                  onClick={() => onSubmitText()}
                >
                  <ArrowUp size={16} strokeWidth={1.5} />
                </button>
              )}
            </div>
          </div>
        ) : (
          <div className="composer-box quick-picker-box">
            {quickDrugs.length > 0 && (
              <div className="quick-chips-row">
                {quickDrugs.map((d) => (
                  <span key={d.id} className="quick-chip">
                    <span>{d.ten_thuoc_short}</span>
                    <button
                      type="button"
                      aria-label={`Gỡ ${d.ten_thuoc_short}`}
                      onClick={() => handleRemoveQuickDrug(d.id)}
                    >
                      <X size={11} strokeWidth={1.8} />
                    </button>
                  </span>
                ))}
              </div>
            )}

            <div className="quick-picker-controls">
              <DrugAutocomplete
                placeholder="Gõ để chọn thuốc từ 55,030 thuốc VN..."
                onSelect={handleAddQuickDrug}
                showExpiredBadge={settings.showExpiredBadge}
                disabled={busy}
              />
              <button
                type="button"
                className="btn-primary quick-analyze-btn"
                disabled={busy || quickDrugs.length === 0}
                onClick={onAnalyzeQuickDrugs}
              >
                {busy ? (
                  <Loader2 size={14} strokeWidth={1.6} className="spin" />
                ) : (
                  <Check size={14} strokeWidth={1.6} />
                )}
                Phân tích ngay ({quickDrugs.length})
              </button>
            </div>
          </div>
        )}

        <div className="disclaimer">
          Thông tin chỉ mang tính tham khảo — không chẩn đoán, không kê đơn, hãy hỏi bác sĩ hoặc dược sĩ trước khi thay đổi thuốc.
        </div>
      </div>
    </>
  );
}
