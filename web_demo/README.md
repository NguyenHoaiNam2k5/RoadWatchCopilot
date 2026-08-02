# 🌐 Web Dashboard (Monitoring)

Thành phần này mô phỏng Trạm kiểm soát trung tâm (Fleet Management) để giám sát các phương tiện theo thời gian thực.
Hệ thống gồm 2 phần: Backend (FastAPI) để nhận dữ liệu từ Edge, và Frontend (React + Vite) để hiển thị giao diện cho BGK xem.

---

## 🚀 1. Chạy Backend (FastAPI)
Backend đóng vai trò tạo kết nối WebSockets để nhận dữ liệu phân tích liên tục từ thư mục `edge_agent`.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Khởi động server (mặc định Port 8000)
uvicorn src.main:app --reload
```

---

## 🎨 2. Chạy Frontend (React + Vite)
Đây là giao diện giả lập HUD (Head-Up Display) hiển thị Camera, Bounding Box và cột Log suy nghĩ của AI theo thời gian thực.

```bash
cd frontend

# Cài đặt thư viện Node.js (Chỉ chạy lần đầu tiên)
npm install

# Khởi động server phát triển (mặc định Port 3000)
npm run dev
```

👉 **Kết quả:** Sau khi cả Backend và Frontend khởi động thành công, hãy mở trình duyệt và truy cập: **`http://localhost:3000`**
