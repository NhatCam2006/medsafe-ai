# MedSafe AI

Hệ thống hỗ trợ kiểm tra trùng hoạt chất & tương tác thuốc tại Việt Nam (Offline-first: DAV + DDInter 2.0 + RAG openFDA/QĐ 5948 + Gemini 2.5 Flash).

## 1. Cấu hình Gemini API Key
Tạo file `backend/.env` từ `backend/.env.example`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```
*(Nếu chưa có key, hệ thống vẫn chạy bình thường với chế độ tóm tắt tự động).*

## 2. Chạy Backend (FastAPI)
```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

## 3. Chạy Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Mở trình duyệt tại `http://localhost:5173`.

## 4. Nạp thêm PDF QĐ 5948/QĐ-BYT vào RAG (tuỳ chọn)
Chép file PDF vào `data/raw/qd5948/` rồi chạy:
```powershell
python scripts/ingest_qd5948.py
```

## 5. Chạy kiểm thử Backend
```powershell
pytest backend/tests/test_api.py -v
```
