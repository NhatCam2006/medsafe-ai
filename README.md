# MedSafe AI

Hệ thống hỗ trợ kiểm tra trùng hoạt chất, tương tác thuốc và quản lý tủ thuốc cá nhân tại Việt Nam.
Dữ liệu lõi: **DAV** (55,030 thuốc lưu hành tại VN) + **DDInter 2.0** (160,235 cặp tương tác) + **RAG** (QĐ 5948/openFDA) + **ML `LightGBM (Graph + Chem)`** (29,813 cặp dự báo tham khảo cho `Unknown`) + **Groq LLM**.

- **Frontend (Vercel):** https://medsafe-ai-self.vercel.app/
- **Backend (Render):** https://medsafe-ai-backend-li0v.onrender.com
- **Database người dùng:** Neon Postgres (`aws-ap-southeast-1`)

---

## 1. Kiến trúc & Tính năng chính

- **Kiểm tra tương tác (`CheckerView`):** Nhập tự nhiên hoặc chọn nhanh thuốc từ autocomplete, gộp kiểm tra với Tủ thuốc, lọc theo mức độ (`Major`/`Moderate`/`Minor`/`Unknown`), xuất báo cáo PDF in sạch (`@media print`).
- **Danh mục thuốc (`DirectoryView`):** Tra cứu 55,030 thuốc VN có phân trang, bộ lọc và slide-over drawer xem chi tiết hoạt chất, thuốc cùng hoạt chất, tóm tắt DDInter & dẫn chứng openFDA.
- **Tủ thuốc gia đình (`CabinetView`):** Đồng bộ cloud trên Neon Postgres, hỗ trợ nhiều hồ sơ (Plus), kiểm tra nhanh toàn bộ tủ thuốc hoặc kiểm tra thuốc mới kèm tủ thuốc.
- **Tìm kiếm nhanh (`Ctrl+K`):** Command Palette mở ở mọi màn hình.
- **Xác thực & Phân quyền:** Google Sign-In (`PyJWT` HS256, `HttpOnly` cookie + Bearer header). Khách được xem giao diện và tra cứu danh mục; gửi kiểm tra `/api/resolve` và `/api/analyze` yêu cầu đăng nhập.
- **Gói Free vs. Plus & Thanh toán:**
  - Server-side quota theo ngày (`Asia/Ho_Chi_Minh`): `free` (5 AI / 15 rule / 6 thuốc / 1 hồ sơ × 5 thuốc / 10 phiên / ẩn dự báo ML), `plus` (100 AI / 200 rule / 20 thuốc / 5 hồ sơ × 50 thuốc / 200 phiên / mở đầy đủ ML).
  - Bảng giá: `Plus Tháng` (`49,000đ / 30 ngày`), `Plus Năm` (`399,000đ / 365 ngày`).
  - Hỗ trợ VietQR (`SePay` / `payOS` fallback) và chế độ `DEMO_BILLING_ENABLED=true` ghi nhận đơn hàng/gói thật vào Neon Postgres.

---

## 2. Biến môi trường

### Backend (`backend/.env` / Render Environment)
```env
GROQ_API_KEY=...
GROQ_EXTRACT_MODEL=openai/gpt-oss-20b
GROQ_REPORT_MODEL=openai/gpt-oss-120b

GOOGLE_CLIENT_ID=...
DATABASE_URL=postgresql://...
JWT_SECRET=...
ALLOWED_ORIGINS=https://medsafe-ai-self.vercel.app,http://localhost:5173
APP_BASE_URL=https://medsafe-ai-self.vercel.app

DEMO_BILLING_ENABLED=true
```
*(Khi chuyển sang thu tiền thật, đặt `DEMO_BILLING_ENABLED=false` và cấu hình thêm `SEPAY_*` hoặc `PAYOS_*`.)*

### Frontend (`frontend/.env` / Vercel Environment)
```env
VITE_API_BASE=https://medsafe-ai-backend-li0v.onrender.com
VITE_GOOGLE_CLIENT_ID=...
```

---

## 3. Chạy local

### Backend (FastAPI)
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Mở `http://localhost:5173` (proxy `/api` trỏ sẵn sang `http://127.0.0.1:8000`).

---

## 4. API chính

- `GET /api/health` — Kiểm tra `data/medsafe.db`, Groq và kết nối DB.
- `GET /api/drugs/autocomplete`, `GET /api/drugs/search`, `GET /api/drugs/{id}` — Tra cứu danh mục thuốc VN.
- `POST /api/auth/google`, `GET /api/auth/me`, `POST /api/auth/logout` — Xác thực Google & JWT.
- `POST /api/resolve`, `POST /api/analyze` — Tách tên thuốc & phân tích tương tác (cần đăng nhập, có kiểm tra quota; Free bị ẩn trường ML).
- `/api/sessions`, `/api/cabinet/*` — Đồng bộ lịch sử và tủ thuốc trên Neon Postgres.
- `/api/billing/*` — Gói dịch vụ, tạo đơn VietQR, webhook SePay/payOS và `POST /api/billing/orders/{order_code}/confirm-demo`.

---

## 5. Script dữ liệu & Kiểm thử

- `python scripts/build_clean_datasets.py` — Làm sạch dữ liệu DAV/DDInter.
- `python scripts/build_sqlite_db.py` — Tạo `data/medsafe.db`.
- `python scripts/ingest_ddi_predictions.py` — Nạp dự báo ML cho các cặp `Unknown`.
- `python scripts/build_rag_openfda.py` — Nạp dẫn chứng openFDA vào RAG.
- `python scripts/ingest_qd5948.py` — Nạp thêm PDF QĐ 5948/QĐ-BYT từ `data/raw/qd5948/`.

Chạy kiểm thử & build:
```powershell
pytest backend/tests/test_api.py -q
cd frontend; npm run build
```

> **Lưu ý y tế:** Thông tin và dự báo ML (`confidence = max(prob_minor, prob_moderate, prob_major)`) chỉ mang tính tham khảo, không thay thế chẩn đoán hay chỉ định của bác sĩ/dược sĩ.
