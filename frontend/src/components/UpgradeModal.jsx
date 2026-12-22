import React, { useEffect, useState } from "react";
import { ArrowRight, Check, ExternalLink, Loader2, RefreshCw, X } from "lucide-react";
import {
  cancelBillingOrder,
  confirmDemoOrder,
  createBillingOrder,
  fetchBillingPlans,
  getBillingOrder,
} from "../api.js";

function formatVnd(amount) {
  return `${Number(amount || 0).toLocaleString("vi-VN")}đ`;
}

export default function UpgradeModal({
  open,
  onClose,
  reason,
  user,
  onRequireLogin,
  onPaidSuccess,
}) {
  const [plansInfo, setPlansInfo] = useState({ configured: false, plans: [] });
  const [selectedPlan, setSelectedPlan] = useState("plus_month");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [activeOrder, setActiveOrder] = useState(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError("");
    setActiveOrder(null);
    fetchBillingPlans()
      .then((res) => setPlansInfo(res))
      .catch(() => setError("Không tải được thông tin gói dịch vụ."));
  }, [open]);

  useEffect(() => {
    if (!open || !activeOrder || activeOrder.status !== "pending") return undefined;
    const timer = setInterval(async () => {
      try {
        const updated = await getBillingOrder(activeOrder.order_code, false);
        setActiveOrder(updated);
        if (updated.status === "paid") onPaidSuccess?.();
      } catch {
        // silent poll
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [open, activeOrder, onPaidSuccess]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const isConfigured = Boolean(
    plansInfo.configured || plansInfo.sepay_configured || plansInfo.payos_configured
  );

  async function handleCheckout() {
    if (!user) {
      onClose();
      onRequireLogin?.("Đăng nhập Google để nâng cấp MedSafe Plus.");
      return;
    }
    setCreating(true);
    setError("");
    try {
      const order = await createBillingOrder(selectedPlan);
      setActiveOrder(order);
    } catch (err) {
      setError(err.message || "Không thể khởi tạo thanh toán.");
    } finally {
      setCreating(false);
    }
  }

  async function handleManualVerify() {
    if (!activeOrder) return;
    setChecking(true);
    setError("");
    try {
      const updated =
        activeOrder.payment_link_id === "demo"
          ? await confirmDemoOrder(activeOrder.order_code)
          : await getBillingOrder(activeOrder.order_code, true);
      setActiveOrder(updated);
      if (updated.status === "paid") {
        onPaidSuccess?.();
      } else {
        setError("Chưa nhận được xác nhận thanh toán. Vui lòng thử lại sau vài giây.");
      }
    } catch (err) {
      setError(err.message || "Không kiểm tra được trạng thái đơn hàng.");
    } finally {
      setChecking(false);
    }
  }

  async function handleCancel() {
    if (!activeOrder) return;
    try {
      await cancelBillingOrder(activeOrder.order_code);
    } catch {
      // ignore
    }
    setActiveOrder(null);
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel upgrade-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="upgrade-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="upgrade-head">
          <div>
            <div className="detail-kicker">MedSafe Plus</div>
            <h2 id="upgrade-modal-title" className="upgrade-title">
              Nâng cấp gói dịch vụ
            </h2>
          </div>
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>

        {reason && <div className="pending-draft-note">{reason}</div>}

        {activeOrder ? (
          <div className="checkout-box">
            {activeOrder.status === "paid" ? (
              <div className="checkout-success">
                <Check size={28} strokeWidth={2} />
                <h3 style={{ margin: 0 }}>Thanh toán thành công</h3>
                <p className="login-modal-desc">MedSafe Plus đã được kích hoạt.</p>
                <button type="button" className="btn-primary" onClick={onClose}>
                  Bắt đầu sử dụng
                </button>
              </div>
            ) : (
              <>
                <div className="checkout-meta">
                  <div>
                    <div className="detail-kicker">Mã đơn hàng</div>
                    <div className="mono">{activeOrder.order_code}</div>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <div className="detail-kicker">Số tiền</div>
                    <div className="mono checkout-amount">
                      {formatVnd(activeOrder.amount_vnd)}
                    </div>
                  </div>
                </div>

                {activeOrder.checkout_url &&
                  (activeOrder.payment_link_id === "sepay" ||
                    activeOrder.payment_link_id === "demo") && (
                    <div className="checkout-qr-wrap">
                      <img
                        src={activeOrder.checkout_url}
                        alt="Mã VietQR"
                        className="checkout-qr-img"
                      />
                      <div className="checkout-bank-line mono">
                        {activeOrder.bank_code} · {activeOrder.account_number}
                      </div>
                      <div className="checkout-bank-line">
                        Nội dung:{" "}
                        <strong className="mono">
                          {activeOrder.memo || activeOrder.qr_code || `MS${activeOrder.order_code}`}
                        </strong>
                      </div>
                    </div>
                  )}

                {error && <div className="inline-error">{error}</div>}

                <div className="checkout-actions">
                  {activeOrder.checkout_url &&
                    activeOrder.payment_link_id !== "sepay" &&
                    activeOrder.payment_link_id !== "demo" && (
                      <a
                        href={activeOrder.checkout_url}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-primary"
                        style={{ textDecoration: "none" }}
                      >
                        <ExternalLink size={14} strokeWidth={1.6} />
                        Mở trang thanh toán
                      </a>
                    )}
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={checking}
                    onClick={handleManualVerify}
                  >
                    {checking ? (
                      <Loader2 size={14} className="spin" />
                    ) : (
                      <RefreshCw size={14} strokeWidth={1.5} />
                    )}
                    Xác nhận đã chuyển khoản
                  </button>
                  <button type="button" className="btn-link" onClick={handleCancel}>
                    Hủy
                  </button>
                </div>
              </>
            )}
          </div>
        ) : (
          <>
            <div className="plan-grid">
              {[
                {
                  code: "plus_month",
                  title: "Plus Tháng",
                  price: "49.000đ",
                  sub: "30 ngày sử dụng",
                },
                {
                  code: "plus_year",
                  title: "Plus Năm",
                  price: "399.000đ",
                  sub: "365 ngày · tiết kiệm 32%",
                },
              ].map((p) => (
                <button
                  key={p.code}
                  type="button"
                  className={`plan-card ${selectedPlan === p.code ? "active" : ""}`}
                  onClick={() => setSelectedPlan(p.code)}
                >
                  <div className="plan-card-title">{p.title}</div>
                  <div className="plan-card-price">{p.price}</div>
                  <div className="plan-card-sub">{p.sub}</div>
                </button>
              ))}
            </div>

            <div className="plan-perks-list">
              {[
                "Mở rộng phân tích tương tác kèm diễn giải AI",
                "Xem dự báo ML tham khảo cho các cặp Unknown",
                "Tủ thuốc đa hồ sơ cho cả gia đình",
                "Đồng bộ lịch sử và tủ thuốc trên mọi thiết bị",
                "Xuất báo cáo PDF sạch, lọc sâu toàn bộ tương tác",
              ].map((text, idx) => (
                <div key={idx} className="plan-perk-row">
                  <Check size={14} strokeWidth={1.8} />
                  <span>{text}</span>
                </div>
              ))}
            </div>

            {error && <div className="inline-error">{error}</div>}

            <div className="upgrade-footer">
              <button
                type="button"
                className="btn-primary"
                disabled={creating || !isConfigured}
                onClick={handleCheckout}
              >
                {creating ? (
                  <Loader2 size={14} className="spin" />
                ) : (
                  <ArrowRight size={14} strokeWidth={1.6} />
                )}
                Tiếp tục thanh toán
              </button>
              <span className="section-meta">Không tự động trừ tiền định kỳ</span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
