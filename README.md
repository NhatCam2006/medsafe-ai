# MedSafe AI

Hệ thống hỗ trợ kiểm tra trùng hoạt chất & tương tác thuốc tại Việt Nam (Offline-first: DAV + DDInter 2.0 + RAG QĐ 5948/openFDA + dự báo ML tham khảo cho cặp `Unknown` + Groq LLM).

## 1. Cấu hình Groq API Key
Tạo file `backend/.env` từ `backend/.env.example`:
```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_EXTRACT_MODEL=openai/gpt-oss-20b
GROQ_REPORT_MODEL=openai/gpt-oss-120b
```
*(Nếu chưa có key hoặc API lỗi, hệ thống vẫn chạy bình thường ở chế độ fallback: tách tên thuốc bằng regex và tóm tắt có cấu trúc.)*

## 2. Chạy Backend (FastAPI)
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API mặc định chạy tại `http://127.0.0.1:8000`.

## 3. Chạy Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Mở trình duyệt tại `http://localhost:5173`. Proxy `/api` được cấu hình sẵn sang `http://127.0.0.1:8000`.

## 4. Các endpoint chính
- `GET /api/health` — Kiểm tra số lượng bản ghi trong `data/medsafe.db` và trạng thái cấu hình Groq.
- `POST /api/resolve` — Chuẩn hóa/tìm tên thuốc từ `queries` (trực tiếp) hoặc `text` (tự nhiên, trích xuất bằng Groq hoặc regex fallback).
- `POST /api/analyze` — Kiểm tra trùng hoạt chất, tương tác cặp từ DDInter 2.0 (kèm dự báo ML tham khảo nếu có bảng `ddi_predictions` cho cặp `Unknown`), cảnh báo Đông dược/thiếu dữ liệu, dẫn chứng RAG và diễn giải tiếng Việt.

## 5. Script dữ liệu (tùy chọn)
- `python scripts/build_clean_datasets.py` — Làm sạch dữ liệu DAV/DDInter.
- `python scripts/build_sqlite_db.py` — Tạo `data/medsafe.db`.
- `python scripts/ingest_ddi_predictions.py` — Nạp dự báo ML cho các cặp `Unknown`.
- `python scripts/build_rag_openfda.py` — Nạp dẫn chứng openFDA vào RAG.
- `python scripts/ingest_qd5948.py` — Nạp thêm PDF QĐ 5948/QĐ-BYT từ `data/raw/qd5948/`.

## 6. Chạy kiểm thử Backend
```powershell
pytest backend/tests/test_api.py -v
```
