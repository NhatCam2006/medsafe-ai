import React, { useEffect, useRef } from "react";
import { X } from "lucide-react";

export default function LoginModal({
  open,
  onClose,
  reason,
  hasPendingDraft,
  googleClientId,
  authError,
  onCredential,
}) {
  const btnSlotRef = useRef(null);

  useEffect(() => {
    if (!open || !googleClientId || !btnSlotRef.current) return;
    let cancelled = false;
    const render = () => {
      if (cancelled || !window.google?.accounts?.id || !btnSlotRef.current) return;
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: (resp) => {
          if (resp?.credential) onCredential(resp.credential);
        },
      });
      btnSlotRef.current.innerHTML = "";
      const isDark = document.documentElement.dataset.theme !== "light";
      window.google.accounts.id.renderButton(btnSlotRef.current, {
        type: "icon",
        theme: isDark ? "filled_black" : "outline",
        size: "large",
        shape: "circle",
      });
    };
    render();
    const timer = setInterval(() => {
      if (window.google?.accounts?.id) {
        render();
        clearInterval(timer);
      }
    }, 300);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [open, googleClientId, onCredential]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="modal-panel login-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="login-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="login-modal-head">
          <h2 id="login-modal-title" className="login-modal-title">
            Đăng nhập
          </h2>
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}>
            <X size={18} strokeWidth={1.5} />
          </button>
        </div>

        <p className="login-modal-desc">
          {reason || "Đăng nhập Google để kiểm tra tương tác thuốc và đồng bộ dữ liệu."}
        </p>

        {hasPendingDraft && (
          <div className="pending-draft-note">
            Câu hỏi đã được giữ lại và sẽ tự gửi sau khi đăng nhập.
          </div>
        )}

        <div className="login-modal-btn-wrap">
          {googleClientId ? (
            <div ref={btnSlotRef} className="google-btn-slot" />
          ) : (
            <div className="auth-error">Chưa cấu hình Google Sign-In.</div>
          )}
          {authError && <div className="auth-error">{authError}</div>}
        </div>
      </div>
    </div>
  );
}
