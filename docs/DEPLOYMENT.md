# Hướng dẫn Triển khai Hệ thống (Deployment Guide)

RoadWatch Copilot hỗ trợ hai chế độ triển khai: **Local Monolithic** (dành cho lập trình viên phát triển) và **Distributed Edge-Cloud** (dành cho thực tế hoặc AWS).

## 1. Triển khai Phát triển (Local Dev)
Sử dụng trên PC/Laptop để lập trình và test toàn bộ hệ thống (AI, Backend, Frontend) trên cùng 1 máy.

**Lệnh khởi chạy:**
```bash
docker compose up -d --build
```
Hệ thống sẽ dùng file `docker-compose.yml` ở thư mục gốc. Biến môi trường sẽ tự động kết nối qua mạng nội bộ Docker.

---

## 2. Triển khai Phân tán (AWS / Edge-Cloud)
Sử dụng khi bạn muốn đặt cục AI (Edge Agent) trên xe / máy chủ GPU, và đặt Web Dashboard (Cloud Node) trên một máy chủ Public khác (ví dụ EC2 t3.medium).

### 2.1. Tại máy Edge (Xe hoặc AWS EC2 GPU)
Máy này chịu trách nhiệm chạy các mô hình AI.

**Lệnh khởi chạy:**
```bash
docker compose -f docker-compose.edge.yml up -d --build
```
*Lưu ý: Nếu Edge là một máy NVIDIA Jetson Orin NX (chip ARM64), hãy chỉnh sửa `docker-compose.edge.yml` thay dòng `dockerfile: Dockerfile.backend` thành `dockerfile: Dockerfile.jetson` để tương thích phần cứng!*

### 2.2. Tại máy Cloud (Web Server)
Máy này chịu trách nhiệm phục vụ giao diện Web. Cần đảm bảo kết nối được về máy Edge.

**Bước 1: Cấu hình địa chỉ trỏ về máy Edge**
Tạo file `.env` ở thư mục gốc chứa source code trên máy Cloud:
```bash
echo "EDGE_AGENT_URL=http://<IP-CỦA-MÁY-EDGE>:8001" > .env
```

**Bước 2: Khởi chạy**
```bash
docker compose -f docker-compose.cloud.yml up -d --build
```

Web sẽ chạy ở port `80` (Frontend) và port `8005` (Backend).

## 3. Kiến trúc Multi-Architecture Docker
- `Dockerfile.backend`: Build cho x86_64 (Intel/AMD) với thư viện `cu118`.
- `Dockerfile.jetson`: Build riêng cho nền tảng ARM64 (L4T) của Jetson, sử dụng Base Image của NVIDIA, tránh bị lỗi mất GPU khi cài thư viện qua `pip`.
