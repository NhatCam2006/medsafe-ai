import React, { useEffect, useRef, useState } from "react";
import { Loader2, Search, X } from "lucide-react";
import { autocompleteDrugs } from "../api.js";

export default function DrugAutocomplete({
  placeholder = "Tìm tên thuốc, hoạt chất hoặc SĐK...",
  onSelect,
  showExpiredBadge = true,
  autoFocus = false,
  disabled = false,
  clearOnSelect = true,
  limit = 8,
  className = "",
}) {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const [error, setError] = useState("");
  const wrapRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (autoFocus) inputRef.current?.focus();
  }, [autoFocus]);

  useEffect(() => {
    const onClickOutside = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setItems([]);
      setError("");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const data = await autocompleteDrugs(trimmed, limit, controller.signal);
        setItems(data?.items || []);
        setActiveIndex(0);
        setOpen(true);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError("Không gợi ý được thuốc lúc này.");
          setItems([]);
        }
      } finally {
        setLoading(false);
      }
    }, 180);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, limit]);

  function handleChoose(drug) {
    if (!drug) return;
    onSelect?.(drug);
    setOpen(false);
    if (clearOnSelect) {
      setQuery("");
      setItems([]);
    } else {
      setQuery(drug.ten_thuoc_short);
    }
  }

  function handleKeyDown(e) {
    if (!open || items.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % items.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev - 1 + items.length) % items.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      handleChoose(items[activeIndex]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div ref={wrapRef} className={`ac-wrap ${className}`}>
      <div className="ac-input-box">
        <Search size={14} strokeWidth={1.5} className="ac-icon" />
        <input
          ref={inputRef}
          type="text"
          value={query}
          disabled={disabled}
          onChange={(e) => {
            setQuery(e.target.value);
            if (!open) setOpen(true);
          }}
          onFocus={() => {
            if (items.length > 0) setOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          aria-label={placeholder}
        />
        {loading && <Loader2 size={13} strokeWidth={1.5} className="spin ac-right-icon" />}
        {!loading && query && (
          <button
            type="button"
            className="ac-clear"
            aria-label="Xóa từ khóa"
            onClick={() => {
              setQuery("");
              setItems([]);
              setOpen(false);
              inputRef.current?.focus();
            }}
          >
            <X size={13} strokeWidth={1.5} />
          </button>
        )}
      </div>

      {open && query.trim().length >= 2 && (
        <div className="ac-dropdown" role="listbox">
          {error ? (
            <div className="ac-empty">{error}</div>
          ) : loading && items.length === 0 ? (
            <div className="ac-empty">Đang tìm thuốc...</div>
          ) : items.length === 0 ? (
            <div className="ac-empty">Không tìm thấy thuốc khớp với &ldquo;{query.trim()}&rdquo;.</div>
          ) : (
            items.map((drug, idx) => (
              <button
                key={drug.id}
                type="button"
                role="option"
                aria-selected={idx === activeIndex}
                className={`ac-item ${idx === activeIndex ? "active" : ""}`}
                onMouseEnter={() => setActiveIndex(idx)}
                onClick={() => handleChoose(drug)}
              >
                <div className="ac-item-top">
                  <span className="ac-item-name">{drug.ten_thuoc_short}</span>
                  <div className="ac-item-tags">
                    {drug.is_herbal && <span className="tag tag-outline">Đông dược</span>}
                    {showExpiredBadge && drug.is_het_han && (
                      <span className="tag tag-quiet">Hết hạn</span>
                    )}
                  </div>
                </div>
                <div className="ac-item-sub">
                  {drug.hoat_chat_raw || "Không rõ hoạt chất"}
                  {drug.ham_luong ? ` · ${drug.ham_luong}` : ""}
                </div>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
