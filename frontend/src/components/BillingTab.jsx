import React, { useEffect, useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { fetchBillingOrders } from "../api.js";
import { formatDateTime } from "../utils/format.js";

const ORDER_STATUS_VI = {
  pending: "Chờ thanh toán",
  paid: "Đã thanh toán",
  cancelled: "Đã hủy",
  expired: "Hết hạn",
};

export default function BillingTab({ user, entitlements, onOpenUpgrade }) {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(false);

  async function loadOrders() {
    if (!user) return;
    setLoading(true);
    try {
      const res = await fetchBillingOrders();
      setOrders(res?.items || []);
    } catch {
      setOrders([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOrders();
  }, [user]);

  if (!user) {
    return (
      <div className="settings-group">
        <div className="settings-card">
          <div className="setting-row">
            <div className="setting-row-info">
              <div className="setting-label">Chưa đăng nhập</div>
              <div className="setting-desc">
                Đăng nhập Google để xem gói dịch vụ, hạn mức sử dụng hằng ngày và lịch sử thanh toán.
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const isPlus = Boolean(entitlements?.is_plus);
  const usage = entitlements?.usage || {};
  const limits = entitlements?.limits || {};

  return (
    <>
      <div className="settings-group">
        <div className="settings-group-title">Gói hiện tại</div>
        <div className="settings-card">
          <div className="setting-row">
            <div className="setting-row-info">
              <div className="setting-label" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span>{isPlus ? "MedSafe Plus" : "Gói Miễn phí (Free)"}</span>
                <span className={`tag ${isPlus ? "tag-ml" : "tag-quiet"}`}>
                  {isPlus ? "PLUS" : "FREE"}
                </span>
              </div>
              <div className="setting-desc">
                {isPlus && entitlements?.expires_at
                  ? `Hiệu lực đến: ${formatDateTime(new Date(entitlements.expires_at).getTime())}`
                  : "Nâng cấp Plus để mở tủ thuốc gia đình, dự báo ML và không giới hạn hợp lý lượt kiểm tra AI."}
              </div>
            </div>
            <button type="button" className="btn-primary" onClick={onOpenUpgrade}>
              <Sparkles size={13} strokeWidth={1.6} />
              {isPlus ? "Gia hạn" : "Nâng cấp Plus"}
            </button>
          </div>
        </div>
      </div>

      <div className="settings-group">
        <div className="settings-group-title">Hạn mức hôm nay</div>
        <div className="settings-card">
          <div className="setting-row">
            <div className="setting-label">Kiểm tra kèm Groq AI</div>
            <span className="mono metric-val">
              {usage.ai_checks ?? 0} / {limits.ai_checks_per_day ?? 5}
            </span>
          </div>
          <div className="setting-row">
            <div className="setting-label">Kiểm tra nhanh không AI</div>
            <span className="mono metric-val">
              {usage.rule_checks ?? 0} / {limits.rule_checks_per_day ?? 15}
            </span>
          </div>
          <div className="setting-row">
            <div className="setting-label">Thuốc trong tủ cá nhân</div>
            <span className="mono metric-val">
              {usage.cabinet_items ?? 0} /{" "}
              {(limits.max_cabinet_profiles ?? 1) * (limits.max_drugs_per_profile ?? 5)}
            </span>
          </div>
        </div>
      </div>

      <div className="settings-group">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div className="settings-group-title">Lịch sử đơn hàng</div>
          <button
            type="button"
            className="btn-link btn-with-icon"
            disabled={loading}
            onClick={loadOrders}
          >
            <RefreshCw size={12} strokeWidth={1.5} />
            Làm mới
          </button>
        </div>
        <div className="settings-card">
          {orders.length === 0 ? (
            <div className="setting-row">
              <div className="setting-desc">Chưa có giao dịch thanh toán nào.</div>
            </div>
          ) : (
            orders.map((ord) => (
              <div key={ord.order_code} className="setting-row">
                <div className="setting-row-info">
                  <div className="setting-label mono">{ord.order_code}</div>
                  <div className="setting-desc">
                    {ord.plan_code === "plus_year" ? "Plus Năm (365 ngày)" : "Plus Tháng (30 ngày)"} ·{" "}
                    {Number(ord.amount_vnd || 0).toLocaleString("vi-VN")}đ
                  </div>
                </div>
                <span className={`tag ${ord.status === "paid" ? "tag-ml" : "tag-quiet"}`}>
                  {ORDER_STATUS_VI[ord.status] || ord.status}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </>
  );
}
